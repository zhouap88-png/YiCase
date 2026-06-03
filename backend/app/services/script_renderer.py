"""M4: 场景 IR → 可执行脚本渲染器。

同一份 IR 渲染三种语言(纯模板,不重跑 AI):
  - pytest + httpx
  - Postman 集合(JSON,可用 Newman 跑)
  - Java + RestAssured

输出:ZIP 打包(脚本 + 配置模板 + README)。
"""
import io
import json
import zipfile
from typing import Any


def _render_pytest(scenarios: list[dict], project_name: str, base_url: str) -> str:
    """渲染 pytest + httpx 测试文件。"""
    lines = [
        '"""自动生成的接口测试 — pytest + httpx',
        f'项目: {project_name}',
        '生成工具: TestFlow',
        '"""',
        'import pytest',
        'import httpx',
        '',
        '',
        'BASE_URL = "http://localhost:8000"  # 从 config.py 或环境变量读取',
        'API_KEY = "your-api-key-here"',
        '',
        '',
        '@pytest.fixture',
        'def client():',
        '    return httpx.Client(base_url=BASE_URL, headers={"Authorization": f"Bearer {API_KEY}"})',
        '',
        '',
    ]

    for i, s in enumerate(scenarios):
        func_name = f"test_{i+1:03d}_{_to_snake(s['name'][:40])}"
        method = s.get("input", {}).get("_method", "GET").upper()
        path = s.get("input", {}).get("_path", "/")
        input_data = s.get("input", {})
        assertions = s.get("assertions", [])

        lines.append(f"def {func_name}(client):")
        lines.append(f'    """{s["name"]}')
        if s.get("description"):
            lines.append(f"    {s['description']}")
        lines.append('    """')

        # 构建请求
        path_with_params = path
        path_params = input_data.get("path_params", {})
        for k, v in path_params.items():
            path_with_params = path_with_params.replace(f"{{{k}}}", str(v))

        query_params = input_data.get("query_params", {})
        headers = input_data.get("headers", {})
        body = input_data.get("body")

        if method in ("POST", "PUT", "PATCH") and body:
            lines.append(f"    payload = {json.dumps(body, ensure_ascii=False)}")
            lines.append(f'    resp = client.{method.lower()}("{path_with_params}", json=payload, headers={json.dumps(headers)})')
        else:
            qp = f", params={json.dumps(query_params)}" if query_params else ""
            hd = f", headers={json.dumps(headers)}" if headers else ""
            lines.append(f'    resp = client.{method.lower()}("{path_with_params}"{qp}{hd})')

        # 断言
        for a in assertions:
            if a.get("type") == "status_code":
                lines.append(f"    assert resp.status_code == {a['expected']}")
            elif a.get("type") == "status_code_range":
                lines.append(f"    assert {a.get('min', 200)} <= resp.status_code <= {a.get('max', 599)}")
            elif a.get("type") == "response_schema":
                lines.append("    data = resp.json()")
                lines.append("    assert isinstance(data, dict)")
            elif a.get("type") == "field_exists":
                lines.append(f"    assert '{a.get('field', '')}' in resp.json()")

        if not assertions:
            lines.append("    assert resp.status_code < 500  # 基本断言:不崩溃")

        lines.append("")
        lines.append("")

    return "\n".join(lines)


def _render_postman(scenarios: list[dict], project_name: str, base_url: str) -> dict:
    """渲染 Postman 集合(JSON)。"""
    items = []
    for s in scenarios:
        method = s.get("input", {}).get("_method", "GET").upper()
        path = s.get("input", {}).get("_path", "/")
        input_data = s.get("input", {})

        # 构建 URL
        path_parts = path.strip("/").split("/")
        url_path = []
        for part in path_parts:
            if part.startswith("{") and part.endswith("}"):
                url_path.append(f":{part[1:-1]}")
            else:
                url_path.append(part)

        request_body = None
        if method in ("POST", "PUT", "PATCH"):
            body = input_data.get("body")
            if body:
                request_body = {
                    "mode": "raw",
                    "raw": json.dumps(body, ensure_ascii=False, indent=2),
                    "options": {"raw": {"language": "json"}},
                }

        query_params = []
        for k, v in (input_data.get("query_params") or {}).items():
            query_params.append({"key": k, "value": str(v), "description": ""})

        header_params = []
        for k, v in (input_data.get("headers") or {}).items():
            header_params.append({"key": k, "value": str(v)})
        header_params.append({"key": "Content-Type", "value": "application/json"})

        item = {
            "name": s["name"],
            "request": {
                "method": method,
                "header": header_params,
                "url": {
                    "raw": f"{{{{'base_url'}}}}/{'/'.join(url_path)}",
                    "host": ["{{base_url}}"],
                    "path": url_path,
                    "query": query_params,
                },
                "body": request_body,
                "description": s.get("description", ""),
            },
            "response": [],
            "event": [
                {
                    "listen": "test",
                    "script": {
                        "exec": _postman_test_scripts(s.get("assertions", [])),
                    },
                }
            ],
        }
        items.append(item)

    return {
        "info": {
            "name": f"{project_name} — 接口测试",
            "description": f"由 TestFlow 自动生成的 Postman 集合\n项目: {project_name}",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "item": items,
        "variable": [
            {"key": "base_url", "value": base_url, "type": "string"},
        ],
    }


def _postman_test_scripts(assertions: list[dict]) -> list[str]:
    """生成 Postman test 脚本。"""
    scripts = ["pm.test('Status code is valid', function() {"]
    for a in assertions:
        if a.get("type") == "status_code":
            scripts.append(f"    pm.response.to.have.status({a['expected']});")
        elif a.get("type") == "status_code_range":
            scripts.append(f"    pm.expect(pm.response.code).to.be.within({a.get('min', 200)}, {a.get('max', 599)});")
    if not any(a.get("type") in ("status_code", "status_code_range") for a in assertions):
        scripts.append("    pm.expect(pm.response.code).to.be.below(500);")
    scripts.append("});")
    return scripts


def _render_java(scenarios: list[dict], project_name: str, base_url: str) -> str:
    """渲染 Java + RestAssured 测试文件。"""
    class_name = _to_pascal(project_name) + "ApiTest"
    lines = [
        f"package com.testflow.{_to_snake(project_name)};",
        "",
        "import io.restassured.RestAssured;",
        "import io.restassured.http.ContentType;",
        "import org.junit.jupiter.api.BeforeAll;",
        "import org.junit.jupiter.api.Test;",
        "import static io.restassured.RestAssured.*;",
        "import static org.hamcrest.Matchers.*;",
        "",
        f"/**",
        f" * 自动生成的接口测试 — RestAssured",
        f" * 项目: {project_name}",
        f" * 生成工具: TestFlow",
        f" */",
        f"public class {class_name} {{",
        "",
        "    @BeforeAll",
        "    static void setUp() {",
        f'        baseURI = "{base_url}";',
        '        // apiKey = System.getenv("API_KEY");',
        "    }",
        "",
    ]

    for i, s in enumerate(scenarios):
        method = s.get("input", {}).get("_method", "GET").upper()
        path = s.get("input", {}).get("_path", "/")
        input_data = s.get("input", {})
        assertions = s.get("assertions", [])

        method_name = f"test{i+1:03d}_{_to_snake(s['name'][:40])}"
        lines.append(f"    @Test")
        lines.append(f"    void {method_name}() {{")

        # 构建请求
        path_with_params = path
        path_params = input_data.get("path_params", {})
        for k, v in path_params.items():
            path_with_params = path_with_params.replace(f"{{{k}}}", str(v))

        body = input_data.get("body")
        query_params = input_data.get("query_params", {})

        call = f'        given()'
        if body:
            lines.append(f'            .contentType(ContentType.JSON)')
            lines.append(f'            .body({json.dumps(json.dumps(body, ensure_ascii=False))})')
        for k, v in query_params.items():
            lines.append(f'            .queryParam("{k}", "{v}")')

        lines.append(f'        .when()')
        lines.append(f'            .{method.lower()}("{path_with_params}")')
        lines.append(f'        .then()')

        for a in assertions:
            if a.get("type") == "status_code":
                lines.append(f'            .statusCode({a["expected"]})')
            elif a.get("type") == "status_code_range":
                lines.append(f'            .statusCode(both(greaterThanOrEqualTo({a.get("min", 200)})).and(lessThanOrEqualTo({a.get("max", 599)})))')
            elif a.get("type") == "response_schema":
                lines.append(f'            .body("$", instanceOf(java.util.Map.class))')

        if not assertions:
            lines.append(f'            .statusCode(lessThan(500))')

        lines.append("    }")
        lines.append("")

    lines.append("}")
    return "\n".join(lines)


def render_and_zip(
    scenarios: list[dict],
    project_name: str,
    base_url: str = "http://localhost:8000",
    formats: list[str] | None = None,
) -> bytes:
    """渲染所有场景并打包成 ZIP。

    formats: 要包含的格式列表,默认全部。
    返回 ZIP 文件的 bytes。
    """
    if formats is None:
        formats = ["pytest", "postman", "java"]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        # README
        readme = _render_readme(project_name, base_url, len(scenarios), formats)
        zf.writestr("README.md", readme)

        # 配置模板
        config = f"""# TestFlow 自动生成 — 配置模板
# 复制为 config.py 并填入实际值

BASE_URL = "{base_url}"
API_KEY = "your-api-key-here"

# 可选:按环境覆盖
# BASE_URL = "https://staging.example.com/api"
# BASE_URL = "https://prod.example.com/api"
"""
        zf.writestr("config.py", config)

        # pytest
        if "pytest" in formats:
            zf.writestr("tests/test_api.py", _render_pytest(scenarios, project_name, base_url))
            zf.writestr("requirements.txt", "pytest>=7.0\nhttpx>=0.24\n")
            zf.writestr("pytest.ini", "[pytest]\ntestpaths = tests\n")

        # Postman
        if "postman" in formats:
            collection = _render_postman(scenarios, project_name, base_url)
            zf.writestr(
                f"{_to_snake(project_name)}_collection.json",
                json.dumps(collection, ensure_ascii=False, indent=2),
            )

        # Java
        if "java" in formats:
            pkg = _to_snake(project_name)
            zf.writestr(
                f"src/test/java/com/testflow/{pkg}/{_to_pascal(project_name)}ApiTest.java",
                _render_java(scenarios, project_name, base_url),
            )
            zf.writestr("pom.xml", _render_pom(project_name))

    return buf.getvalue()


def _render_readme(project_name: str, base_url: str, scenario_count: int, formats: list[str]) -> str:
    lines = [
        f"# {project_name} — 接口自动化测试",
        "",
        f"由 **TestFlow** 自动生成,共 {scenario_count} 个测试场景。",
        "",
        "## 快速开始",
        "",
    ]
    if "pytest" in formats:
        lines += [
            "### pytest + httpx",
            "```bash",
            "pip install -r requirements.txt",
            "pytest -v",
            "```",
            "",
        ]
    if "postman" in formats:
        lines += [
            "### Postman / Newman",
            "```bash",
            "newman run *_collection.json --env-var base_url=http://localhost:8000",
            "```",
            "",
        ]
    if "java" in formats:
        lines += [
            "### Java + RestAssured",
            "```bash",
            "mvn test",
            "```",
            "",
        ]
    lines += [
        "## 配置",
        "",
        "编辑 `config.py` 设置 `BASE_URL` 和 `API_KEY`。",
        "",
        "## 说明",
        "",
        "- 测试用例由 AI + 规则自动生成,请根据实际环境调整",
        "- 部分场景需要特定的测试数据(占位符格式 `{{field_name}}`)",
        "- 建议先在测试环境运行,通过后再集成到 CI/CD",
    ]
    return "\n".join(lines)


def _render_pom(project_name: str) -> str:
    artifact = _to_snake(project_name)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.testflow</groupId>
    <artifactId>{artifact}</artifactId>
    <version>1.0-SNAPSHOT</version>
    <properties>
        <maven.compiler.source>17</maven.compiler.source>
        <maven.compiler.target>17</maven.compiler.target>
    </properties>
    <dependencies>
        <dependency>
            <groupId>io.rest-assured</groupId>
            <artifactId>rest-assured</artifactId>
            <version>5.4.0</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
"""


def _to_snake(text: str) -> str:
    """简单 snake_case 转换。"""
    import re
    text = re.sub(r'[^a-zA-Z0-9一-鿿]+', '_', text).strip('_').lower()
    return text or "unnamed"


def _to_pascal(text: str) -> str:
    """简单 PascalCase 转换。"""
    parts = _to_snake(text).split('_')
    return ''.join(p.capitalize() for p in parts) or "Unnamed"
