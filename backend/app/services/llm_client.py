"""LLM 调用封装。

用 instructor 让 LLM 输出直接走 Pydantic 校验,替代旧版手写 JSON 修复。
"""
import json
from typing import Any, Literal

import instructor
from openai import OpenAI
from pydantic import BaseModel, Field

from app.config import settings
from app.prompts import (
    REQUIREMENT_ANALYSIS_USER,
    REQUIREMENT_SPLITTER_SYSTEM,
    TEST_CASE_DESIGN_USER,
    TEST_CASE_DESIGNER_SYSTEM,
    TEST_POINT_GENERATOR_SYSTEM,
    TEST_POINT_USER,
    render_prompt,
)

Priority = Literal["high", "medium", "low"]

# 默认的测试类别和设计方法(后续 Week 4 可以做成配置)
DEFAULT_TEST_CATEGORIES = (
    "functional(功能测试), performance(性能测试), "
    "security(安全测试), compatibility(兼容性测试)"
)
DEFAULT_DESIGN_METHODS = (
    "equivalence_partitioning(等价类划分), boundary_value(边界值分析), "
    "decision_table(判定表), state_transition(状态转换), "
    "scenario(场景法), error_guessing(错误推测)"
)


# === Pydantic 输出契约 ===


class RequirementPointDraft(BaseModel):
    content: str = Field(description="需求点的完整描述")
    module: str = Field(description="所属功能模块名")
    priority: Priority
    order_index: int = Field(ge=1)


class SplitRequirementsResponse(BaseModel):
    requirement_points: list[RequirementPointDraft]


class TestPointDraft(BaseModel):
    content: str
    test_type: str = Field(description="测试类别 code,如 functional/performance/security")
    design_method: str = Field(description="测试设计方法 code")
    priority: Priority


class GenerateTestPointsResponse(BaseModel):
    test_points: list[TestPointDraft]


class TestStepDraft(BaseModel):
    step: int
    action: str
    expected: str


class TestCaseDraft(BaseModel):
    test_point_id: int = Field(description="关联的测试点 ID")
    title: str
    description: str = ""
    preconditions: str = ""
    test_steps: list[TestStepDraft]


class DesignTestCasesResponse(BaseModel):
    test_cases: list[TestCaseDraft]


# === M3: 场景 IR ===


class ScenarioAssertion(BaseModel):
    type: str = Field(description="断言类型:status_code / field_value / field_exists / response_time")
    field: str = ""
    operator: str = ""
    # 用 Any 而非窄类型——LLM 有时返回 list/dict 等复杂值,严格校验会导致 3 次重试全挂
    expected: Any = None


class FlowStep(BaseModel):
    step: int
    endpoint: str = Field(description="端点路径,如 GET /users/{id}")
    input: dict = Field(default_factory=dict, description="该步骤的输入参数")
    assertions: list[ScenarioAssertion] = Field(default_factory=list)


class ScenarioDraft(BaseModel):
    name: str
    description: str = ""
    priority: str = Field(default="P1", description="P0/P1/P2")
    input: dict = Field(default_factory=dict, description="输入:{path_params, query_params, headers, body}")
    assertions: list[ScenarioAssertion] = Field(default_factory=list)
    flow_steps: list[FlowStep] = Field(default_factory=list, description="跨接口流程步骤(非空=流程场景)")


class GenerateScenariosResponse(BaseModel):
    scenarios: list[ScenarioDraft]


# === 客户端 ===


def _get_llm(base_url: str | None = None, api_key: str | None = None):
    key = api_key or settings.openai_api_key
    if not key:
        raise RuntimeError(
            "OPENAI_API_KEY is not configured. Set it in .env to enable AI features."
        )
    client = OpenAI(api_key=key, base_url=base_url or settings.openai_base_url)
    return instructor.from_openai(client)


def _model(model: str | None) -> str:
    return model or settings.default_model


# === 调用方法 ===


def split_requirements(
    document_content: str,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    system_prompt: str | None = None,
) -> SplitRequirementsResponse:
    """阶段 1:把 SOW 拆成需求点。"""
    llm = _get_llm(base_url, api_key)
    return llm.chat.completions.create(
        model=_model(model),
        response_model=SplitRequirementsResponse,
        messages=[
            {"role": "system", "content": system_prompt or REQUIREMENT_SPLITTER_SYSTEM},
            {
                "role": "user",
                "content": render_prompt(REQUIREMENT_ANALYSIS_USER, content=document_content),
            },
        ],
    )


def generate_test_points(
    requirement_content: str,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    system_prompt: str | None = None,
) -> GenerateTestPointsResponse:
    """阶段 2:为单个需求点生成测试点。"""
    llm = _get_llm(base_url, api_key)
    return llm.chat.completions.create(
        model=_model(model),
        response_model=GenerateTestPointsResponse,
        messages=[
            {"role": "system", "content": system_prompt or TEST_POINT_GENERATOR_SYSTEM},
            {
                "role": "user",
                "content": render_prompt(
                    TEST_POINT_USER,
                    content=requirement_content,
                    test_categories=DEFAULT_TEST_CATEGORIES,
                    design_methods=DEFAULT_DESIGN_METHODS,
                ),
            },
        ],
    )


def design_test_cases(
    test_points: list[dict],
    requirement_content: str = "",
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    system_prompt: str | None = None,
) -> DesignTestCasesResponse:
    """阶段 3:为一批测试点设计测试用例。

    test_points 是字典列表,每个字典必须包含:
      id / content / test_type / design_method / priority / requirement_point_id
    """
    llm = _get_llm(base_url, api_key)
    return llm.chat.completions.create(
        model=_model(model),
        response_model=DesignTestCasesResponse,
        messages=[
            {"role": "system", "content": system_prompt or TEST_CASE_DESIGNER_SYSTEM},
            {
                "role": "user",
                "content": render_prompt(
                    TEST_CASE_DESIGN_USER,
                    test_points=json.dumps(test_points, ensure_ascii=False, indent=2),
                    requirement_content=requirement_content,
                ),
            },
        ],
    )


def generate_business_scenarios(
    endpoint_info: dict,
    requirement_content: str = "",
    test_points: list[dict] | None = None,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    system_prompt: str | None = None,
) -> GenerateScenariosResponse:
    """M3 业务层:从需求点 + 端点信息生成业务断言和跨接口流程场景。"""
    from app.prompts import SCENARIO_GENERATOR_SYSTEM, SCENARIO_USER

    llm = _get_llm(base_url, api_key)
    return llm.chat.completions.create(
        model=_model(model),
        response_model=GenerateScenariosResponse,
        messages=[
            {"role": "system", "content": system_prompt or SCENARIO_GENERATOR_SYSTEM},
            {
                "role": "user",
                "content": render_prompt(
                    SCENARIO_USER,
                    method=endpoint_info.get("method", ""),
                    path=endpoint_info.get("path", ""),
                    summary=endpoint_info.get("summary", ""),
                    description=endpoint_info.get("description", ""),
                    request_body_fields=", ".join(endpoint_info.get("body_fields", [])),
                    response_codes=", ".join(endpoint_info.get("response_codes", [])),
                    requirement_content=requirement_content or "(无关联需求)",
                    test_points=json.dumps(test_points or [], ensure_ascii=False, indent=2),
                ),
            },
        ],
    )

# === 用例优化(第 4 阶段智能体) ===


class OptimizedTestCase(BaseModel):
    id: int = Field(description="原测试用例的 ID")
    title: str
    description: str = ""
    preconditions: str = ""
    test_steps: list[TestStepDraft]
    test_data: str = ""
    priority: str = "P1"
    design_method: str = ""
    test_type: str = "functional"


class OptimizeTestCasesResponse(BaseModel):
    optimized_cases: list[OptimizedTestCase]


def optimize_test_cases(
    test_cases: list[dict],
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    system_prompt: str | None = None,
) -> OptimizeTestCasesResponse:
    """第 4 阶段:优化已有的测试用例(步骤补全、质量提升)。"""
    from app.prompts import TEST_CASE_BATCH_OPTIMIZE_USER, TEST_CASE_OPTIMIZER_SYSTEM

    llm = _get_llm(base_url, api_key)
    return llm.chat.completions.create(
        model=_model(model),
        response_model=OptimizeTestCasesResponse,
        messages=[
            {"role": "system", "content": system_prompt or TEST_CASE_OPTIMIZER_SYSTEM},
            {
                "role": "user",
                "content": render_prompt(
                    TEST_CASE_BATCH_OPTIMIZE_USER,
                    test_cases=json.dumps(test_cases, ensure_ascii=False, indent=2),
                ),
            },
        ],
    )
