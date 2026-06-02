"""端点↔需求点自动匹配(M2)。

纯程序匹配,零 AI。规则:
1. tag ↔ 模块名:端点 tags 包含模块名关键词
2. HTTP 动词 ↔ 业务动作:POST=创建/新增,GET=查询/获取,PUT=更新/修改,DELETE=删除
3. 路径关键词 ↔ 需求点标题:ep.path 的资源名 vs rp.title 关键词
4. summary ↔ 需求点内容:ep.summary vs rp.content/title 关键词重叠
"""
import re
from collections import defaultdict

from sqlmodel import Session, select

from app.models.endpoint_match import EndpointMatch
from app.models.interface_spec import ApiEndpoint
from app.models.module import Module
from app.models.requirement import RequirementPoint

# HTTP 动词 → 业务动作关键词
VERB_ACTION_MAP = {
    "POST": ["创建", "新增", "添加", "注册", "上传", "提交", "新建", "录入"],
    "GET": ["查询", "获取", "列表", "详情", "搜索", "浏览", "查看", "读取"],
    "PUT": ["更新", "修改", "编辑", "变更", "调整"],
    "DELETE": ["删除", "移除", "撤销", "取消", "清除"],
}

# 路径资源名 → 中文关键词(常见 RESTful 资源)
PATH_RESOURCE_MAP = {
    "user": ["用户", "账号", "登录", "注册"],
    "auth": ["认证", "登录", "注册", "鉴权"],
    "project": ["项目"],
    "module": ["模块"],
    "test-case": ["测试用例", "用例"],
    "test-point": ["测试点"],
    "requirement": ["需求", "需求点"],
    "file": ["文件", "文档", "SOW"],
    "execution": ["执行", "执行记录"],
    "spec": ["规范", "接口规范", "Swagger"],
    "endpoint": ["端点", "接口"],
    "generation": ["生成", "AI 生成"],
    "job": ["任务", "异步任务"],
    "config": ["配置", "AI 配置"],
    "model": ["模型", "AI 模型"],
    "provider": ["服务商", "接入点"],
    "task": ["任务配置"],
    "swagger": ["Swagger", "接口"],
}


def _extract_path_resources(path: str) -> list[str]:
    """从路径中提取资源名(去掉参数和前缀)。"""
    # /projects/{project_id}/test-cases → ['project', 'test-case']
    parts = path.strip("/").split("/")
    resources = []
    for p in parts:
        if p.startswith("{"):
            continue
        # 去掉复数 s
        clean = p.rstrip("s")
        resources.append(clean)
    return resources


def _keywords_from_text(text: str) -> set[str]:
    """从中文文本中提取关键词(简单分词:按标点/空格分割,取 2+ 字符的片段)。"""
    if not text:
        return set()
    # 按标点和空格分割
    parts = re.split(r'[,，。；;：:、\s/\-_\(\)（）]+', text)
    return {p.strip() for p in parts if len(p.strip()) >= 2}


def auto_match(project_id: int, session: Session) -> list[EndpointMatch]:
    """对项目下所有端点,用规则召回候选需求点,返回新建的匹配列表。"""
    # 清除旧的自动匹配
    old_matches = session.exec(
        select(EndpointMatch).where(
            EndpointMatch.project_id == project_id,
            EndpointMatch.match_source != "manual",
        )
    ).all()
    for m in old_matches:
        session.delete(m)

    endpoints = session.exec(
        select(ApiEndpoint).where(ApiEndpoint.project_id == project_id)
    ).all()

    # 项目下所有需求点(带模块名)
    rps_with_modules = session.exec(
        select(RequirementPoint, Module.name)
        .join(Module, Module.id == RequirementPoint.module_id)
        .where(Module.project_id == project_id)
    ).all()

    if not endpoints or not rps_with_modules:
        return []

    # 预处理需求点关键词
    rp_keywords: dict[int, set[str]] = {}
    for rp, mod_name in rps_with_modules:
        kw = _keywords_from_text(rp.title) | _keywords_from_text(rp.content)
        kw.add(mod_name)  # 模块名也是关键词
        rp_keywords[rp.id] = kw

    new_matches: list[EndpointMatch] = []

    for ep in endpoints:
        scores: dict[int, list[tuple[float, str]]] = defaultdict(list)

        ep_tags = set(ep.tags) if ep.tags else set()
        ep_resources = _extract_path_resources(ep.path)
        ep_summary_kw = _keywords_from_text(ep.summary or "")
        verb = ep.method.upper()

        for rp, mod_name in rps_with_modules:
            rp_kw = rp_keywords[rp.id]

            # 规则 1:tag ↔ 模块名
            if ep_tags and mod_name:
                for tag in ep_tags:
                    if mod_name in tag or tag in mod_name:
                        scores[rp.id].append((0.8, "auto_tag"))
                        break

            # 规则 2:HTTP 动词 ↔ 业务动作
            action_kw = VERB_ACTION_MAP.get(verb, [])
            for ak in action_kw:
                if ak in rp.title or ak in (rp.content or ""):
                    scores[rp.id].append((0.5, "auto_verb"))
                    break

            # 规则 3:路径关键词 ↔ 需求点标题
            for res in ep_resources:
                cn_keywords = PATH_RESOURCE_MAP.get(res, [])
                for ck in cn_keywords:
                    if ck in rp.title or ck in (rp.content or ""):
                        scores[rp.id].append((0.7, "auto_keyword"))
                        break

            # 规则 4:summary ↔ 需求点关键词重叠
            if ep_summary_kw and rp_kw:
                overlap = ep_summary_kw & rp_kw
                if overlap:
                    conf = min(0.3 + 0.1 * len(overlap), 0.9)
                    scores[rp.id].append((conf, "auto_keyword"))

        # 取每个需求点的最高分,取 top 3
        best_per_rp = {}
        for rp_id, score_list in scores.items():
            best = max(score_list, key=lambda x: x[0])
            if best[0] >= 0.3:
                best_per_rp[rp_id] = best

        top3 = sorted(best_per_rp.items(), key=lambda x: -x[1][0])[:3]
        for rp_id, (conf, source) in top3:
            match = EndpointMatch(
                endpoint_id=ep.id,
                requirement_point_id=rp_id,
                project_id=project_id,
                confidence=round(conf, 2),
                match_source=source,
            )
            session.add(match)
            new_matches.append(match)

    session.commit()
    return new_matches
