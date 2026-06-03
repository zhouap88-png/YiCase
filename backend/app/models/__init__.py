"""数据模型集中导出。

集中导出的目的:让 alembic autogenerate 能扫到所有 table 类。
导入顺序按依赖关系排:被引用的在前。
"""
from app.models.user import User
from app.models.project import Project
from app.models.module import Module
from app.models.requirement import RequirementFile, RequirementPoint
from app.models.test_point import TestPoint
from app.models.test_case import TestCase, TestCaseExecution
from app.models.llm_provider import LLMProvider
from app.models.llm_model import LLMModel
from app.models.task_config import TaskConfig
from app.models.job import Job
from app.models.interface_spec import InterfaceSpec, ApiEndpoint
from app.models.endpoint_match import EndpointMatch
from app.models.automation_scenario import AutomationScenario

__all__ = [
    "User",
    "Project",
    "Module",
    "RequirementFile",
    "RequirementPoint",
    "TestPoint",
    "TestCase",
    "TestCaseExecution",
    "LLMProvider",
    "LLMModel",
    "TaskConfig",
    "Job",
    "InterfaceSpec",
    "ApiEndpoint",
    "EndpointMatch",
    "AutomationScenario",
]
