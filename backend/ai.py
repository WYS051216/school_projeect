"""DeepSeek 大模型调用封装（能力证据抽取）。"""
import json
import os
import re

import httpx
from dotenv import load_dotenv

# 从 backend/.env 读取环境密钥；用户在设置页保存的密钥优先级更高
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
API_URL = "https://api.deepseek.com/chat/completions"
MODEL = "deepseek-chat"
_USER_API_KEY = ""


def set_user_api_key(api_key):
    """更新当前进程使用的用户密钥；空值表示移除用户密钥。"""
    global _USER_API_KEY
    _USER_API_KEY = (api_key or "").strip()


def get_api_key():
    """用户填写的密钥优先，未配置时回退到环境变量。"""
    return _USER_API_KEY or DEEPSEEK_API_KEY


def key_source():
    if _USER_API_KEY:
        return "user"
    if DEEPSEEK_API_KEY:
        return "env"
    return "none"


def _auth_headers():
    api_key = get_api_key()
    if not api_key:
        raise RuntimeError("未配置 DeepSeek API Key，请在「设置」页填写自己的密钥")
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def _post(url, **kwargs):
    try:
        return httpx.post(url, **kwargs)
    except httpx.RequestError as e:
        raise RuntimeError(f"无法连接 DeepSeek 服务：{e}") from e

SYSTEM_PROMPT = (
    "你是一名资深技术简历顾问。用户会提供若干篇学习笔记或项目经历材料，"
    "请你从中提炼出「适合直接写进技术简历的能力条目」。"
    "要求："
    "1. 条目要概括、宏观，是简历级别的技能，不是零碎知识点；"
    "例如不要写「Redis 的 AOF 持久化」，而要写成「Redis（掌握持久化、主从复制、哨兵高可用与集群）」。"
    "2. 同类技术要合并：例如「智能指针、移动语义、RAII」应合并为一条「C++ 现代特性」。"
    "3. description 用简历语言写：以「熟悉/掌握/了解」开头，说明掌握程度、覆盖要点、以及能做什么。"
    "4. 数量宁少勿滥，把碎片合并成有分量的条目，整体 5~15 条为宜。"
    "严格只输出一个 JSON 对象，形如："
    '{"abilities": [{"kind": "skill|project|achievement", "name": "能力名称", '
    '"description": "简历式描述", "source": "来源文档标题"}]}。'
    "不要输出任何 JSON 之外的文字。"
    "kind 只能是 skill（技能）、project（项目）、achievement（成果）之一；"
    "name 简短（15 字以内）；source 填这条能力出自哪些文档的标题，多个用顿号分隔，无法确定就留空。"
)


def _build_user_prompt(docs, material_kind="note"):
    parts = []
    # 代码文件很啰嗦，抽取能力只需开头部分；笔记是散文，多留一些
    limit = 1200 if material_kind == "project" else 2000
    for d in docs[:15]:  # 最多 15 篇，防止超出模型上下文
        content = (d.get("content") or "")[:limit]
        parts.append(f"【{d.get('title', '')}】\n{content}")
    body = "\n\n---\n\n".join(parts)

    if material_kind == "project":
        head = "以下是用户的「项目经历」材料：\n\n"
        note = "（这些是项目经历材料，请从中抽取项目（project），以及项目所体现出的技能（skill）。）"
    elif material_kind == "achievement":
        head = "以下是用户的「成果 / 证书」材料：\n\n"
        note = "（这些是成果、证书、获奖等材料，请从中抽取成果（achievement）。）"
    else:
        head = "以下是用户的「学习笔记」材料：\n\n"
        note = "（这些是学习笔记，内容属于技能知识，请只抽取技能（skill），不要把笔记内容误归类为项目（project）或成果（achievement）。）"

    return head + body + "\n\n" + note


def _recover_partial_json(content):
    """JSON 被 max_tokens 截断时，尽力提取已完整解析的数组元素。"""
    start = content.find("[")
    if start < 0:
        return []
    content = content[start:]
    decoder = json.JSONDecoder()
    items = []
    i = 1
    n = len(content)
    while i < n:
        while i < n and content[i] in " \t\n\r,":
            i += 1
        if i >= n or content[i] == "]":
            break
        try:
            obj, end = decoder.raw_decode(content, i)
            items.append(obj)
            i = end
        except json.JSONDecodeError:
            break
    return items


def _parse_abilities_json(content):
    """解析 DeepSeek 返回，兼容数组 / {"abilities": [...]}，并容错截断。"""
    content = content.strip()
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        parsed = _recover_partial_json(content)

    if isinstance(parsed, dict):
        abilities = parsed.get("abilities", [])
    elif isinstance(parsed, list):
        abilities = parsed
    else:
        abilities = []
    return abilities if isinstance(abilities, list) else []


def extract_abilities(docs, material_kind="note"):
    """调用 DeepSeek，从 docs（[{"title","content"}]）中抽取能力证据。

    material_kind: "note"（学习笔记，只抽技能/成果）或 "project"（项目经历，抽项目/技能/成果）。
    返回 [{"kind","name","description","source"}...]；出错时抛 RuntimeError。
    """
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(docs, material_kind)},
        ],
        "temperature": 0.2,
        "max_tokens": 2500,  # 抽 5~15 条能力足够，给多了模型会一直生成，白等
        "response_format": {"type": "json_object"},
    }

    resp = _post(
        API_URL,
        headers=_auth_headers(),
        json=payload,
        timeout=120,
        trust_env=False,  # 绕过系统代理直连
    )
    if resp.status_code != 200:
        raise RuntimeError(f"DeepSeek 调用失败（{resp.status_code}）：{resp.text[:300]}")

    data = resp.json()
    content = data["choices"][0]["message"]["content"]

    abilities = _parse_abilities_json(content)
    if not abilities:
        raise RuntimeError("DeepSeek 未返回有效结果，请减少选择的文档数量后重试")

    result = []
    for item in abilities:
        if not isinstance(item, dict):
            continue
        result.append(
            {
                "kind": item.get("kind", "skill"),
                "name": str(item.get("name", "")).strip() or "未命名能力",
                "description": str(item.get("description", "")).strip(),
                "source": str(item.get("source", "")).strip(),
            }
        )
    return result


RESUME_SKILLS_PROMPT = (
    "你现在是一位资深的大厂技术 HR 和高级简历指导专家。"
    "用户会提供目标岗位和一份原始技术栈（能力证据）列表。"
    "请围绕目标岗位，把这些技术栈高度压缩并重构为「可以直接粘贴到单页简历上」的专业技能模块。"
    "严格约束条件："
    "1. 模块化排版：使用加粗的分类标题（如「C++ 与架构设计」「系统与网络并发」等）独立成行，"
    "绝对禁止在每一条技能前重复分类名称。"
    "2. 极度精简：每个分类下保留 2~3 个核心项目符号（Bullet Points），每条控制在 1 行以内（最多 50 个中文字符）。"
    "3. 高密度合并：将同维度的技术点强行合并，例如将「智能指针、右值引用、Lambda」统一概括为"
    "「熟练运用 C++11-20 现代特性」；将「进程生命周期、僵尸进程、资源回收」合并为一句话。"
    "4. 剔除冗余：删掉「了解、熟悉」等口水话连用，直接突出核心能力；删去过度基础的名词（如「三次握手」「代码段」）。"
    "输出格式要求（严格参照此模板生成，分类标题用 Markdown 加粗，方括号 [...] 是占位符，"
    "请替换为实际提炼的、真实具体的技能内容，不要输出占位符本身）："
    "**C++ 与架构设计**"
    ""
    "熟练运用 C++11-20 现代特性与 STL 组件，具备 RAII 与防御性编程意识。"
    ""
    "[提炼合并后的技能点 2]"
    ""
    "**系统与网络并发**"
    ""
    "[提炼合并后的技能点 1]"
    ""
    "[提炼合并后的技能点 2]"
    "只输出专业技能模块正文，不要任何额外解释。"
)


def generate_resume_skills(abilities, target_position):
    """根据能力证据 + 目标岗位，生成简历「专业技能」栏目文本。

    abilities: [{"name","description","kind"}...]
    返回纯文本；出错时抛 RuntimeError。
    """
    lines = []
    for i, a in enumerate(abilities, 1):
        desc = (a.get("description") or "").strip()
        lines.append(f"{i}. {a.get('name', '')}：{desc}" if desc else f"{i}. {a.get('name', '')}")
    ability_text = "\n".join(lines) or "（无）"

    user_content = (
        f"目标岗位：{target_position}\n\n"
        f"用户已确认的能力证据：\n{ability_text}\n\n"
        "请据此生成简历「专业技能」模块内容。"
    )

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": RESUME_SKILLS_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "temperature": 0.2,
        "max_tokens": 2000,
    }

    resp = _post(
        API_URL,
        headers=_auth_headers(),
        json=payload,
        timeout=120,
        trust_env=False,  # 绕过系统代理直连
    )
    if resp.status_code != 200:
        raise RuntimeError(f"DeepSeek 调用失败（{resp.status_code}）：{resp.text[:300]}")

    data = resp.json()
    content = data["choices"][0]["message"]["content"].strip()
    if not content:
        raise RuntimeError("DeepSeek 未返回有效结果，请重试")
    return content


def _parse_json_object(content):
    """容错解析 DeepSeek 返回的 JSON 对象。

    处理：Markdown 代码块包裹、JSON 前后多余文字。返回 dict；失败返回 None。
    """
    if not content:
        return None
    content = content.strip()
    # 去掉 Markdown 代码块标记（```json ... ```）
    content = re.sub(r"^```[a-zA-Z]*\s*", "", content)
    content = re.sub(r"\s*```$", "", content).strip()
    # 提取第一个 { 到最后一个 } 之间的内容
    start = content.find("{")
    end = content.rfind("}")
    if start < 0 or end < start:
        return None
    content = content[start : end + 1]
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


FULL_RESUME_PROMPT = (
    "你是一名资深技术简历撰写专家。用户会提供目标岗位和一组能力证据（分为技能、项目、成果三类）。"
    "请据此生成技术简历中「专业技能、项目经历、荣誉与成果、自我评价」四部分内容。"
    "严格只输出一个 JSON 对象，结构如下："
    '{"skills": ["技能描述1", "技能描述2"], '
    '"projects": [{"time": "时间", "name": "项目名称", "role": "担任角色", "bullets": ["要点1", "要点2"]}], '
    '"achievements": ["成果1", "成果2"], '
    '"self_eval": "自我评价一段文字"}'
    "约束条件："
    "1. skills：把「技能」类证据提炼合并为 3~6 条，每条一句话，以「掌握 / 熟悉 / 了解」开头，突出与目标岗位相关的核心技能。"
    "2. projects：把「项目」类证据改写为 1~4 个项目；每个项目的 bullets 写 2~3 条，写清职责、技术栈与成果，尽量量化；"
    "time 尽量从证据中提取（如「2024.06-2024.09」）；若证据里没有时间信息就留空字符串，不要编造，也不要写「待补充」之类的占位文字；role 写该项目中承担的角色，若没有就留空。"
    "3. achievements：把「成果」类证据整理为简短列表；若没有此类证据，返回空数组 []。"
    "4. self_eval：结合用户能力与目标岗位，写一段 60~120 字的中文自我评价。"
    "5. 绝对不要编造用户证据之外的信息（不要虚构具体数字、奖项、公司名）。"
    "只输出 JSON 对象本身，不要输出任何 JSON 之外的文字，也不要 Markdown 代码块。"
)


def generate_full_resume(abilities, target_position):
    """根据能力证据 + 目标岗位，生成简历中由 AI 生成部分的结构化内容。

    abilities: [{"name","description","kind"}...]
    返回 {"skills": [...], "projects": [...], "achievements": [...], "self_eval": "..."}
    出错时抛 RuntimeError。
    """
    skills = [a for a in abilities if a.get("kind") == "skill"]
    projects = [a for a in abilities if a.get("kind") == "project"]
    achievements = [a for a in abilities if a.get("kind") == "achievement"]

    def fmt(items):
        if not items:
            return "（无）"
        lines = []
        for i, a in enumerate(items, 1):
            desc = (a.get("description") or "").strip()
            lines.append(f"{i}. {a.get('name', '')}：{desc}" if desc else f"{i}. {a.get('name', '')}")
        return "\n".join(lines)

    user_content = (
        f"目标岗位：{target_position or '技术研发类'}\n\n"
        f"【技能类能力证据】\n{fmt(skills)}\n\n"
        f"【项目类能力证据】\n{fmt(projects)}\n\n"
        f"【成果类能力证据】\n{fmt(achievements)}\n\n"
        "请据此生成上述 JSON。"
    )

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": FULL_RESUME_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "temperature": 0.2,
        "max_tokens": 3000,
        "response_format": {"type": "json_object"},
    }

    resp = _post(
        API_URL,
        headers=_auth_headers(),
        json=payload,
        timeout=120,
        trust_env=False,  # 绕过系统代理直连
    )
    if resp.status_code != 200:
        raise RuntimeError(f"DeepSeek 调用失败（{resp.status_code}）：{resp.text[:300]}")

    data = resp.json()
    content = data["choices"][0]["message"]["content"]
    if not content:
        raise RuntimeError("DeepSeek 未返回有效结果，请重试")

    parsed = _parse_json_object(content)
    if not parsed:
        raise RuntimeError("DeepSeek 返回的内容无法解析为 JSON，请重试")

    # 兜底：确保各字段类型正确
    parsed.setdefault("skills", [])
    parsed.setdefault("projects", [])
    parsed.setdefault("achievements", [])
    parsed.setdefault("self_eval", "")
    return parsed


def _post_json(system_prompt, user_content, max_tokens=2500):
    """调用模型并解析 JSON 对象；出错抛 RuntimeError。"""
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    resp = _post(
        API_URL,
        headers=_auth_headers(),
        json=payload,
        timeout=120,
        trust_env=False,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"DeepSeek 调用失败（{resp.status_code}）：{resp.text[:300]}")
    parsed = _parse_json_object(resp.json()["choices"][0]["message"]["content"])
    if not parsed:
        raise RuntimeError("DeepSeek 返回的内容无法解析，请重试")
    return parsed


GAP_PROMPT = (
    "你是一名技术招聘专家。用户会提供一份目标岗位描述（JD）和求职者已确认的能力证据清单。"
    "请把 JD 中的每条岗位要求逐项对照能力证据，给出三类结论。"
    "严格只输出一个 JSON 对象："
    '{"summary": "一句话总结，如：共识别 7 项岗位要求：已匹配 3 项、证据较弱 2 项、暂缺 2 项。",'
    ' "matched": [{"requirement": "岗位要求", "evidence": "匹配的能力依据", "source": "来源"}],'
    ' "weak": [{"requirement": "岗位要求", "evidence": "现有相关依据", "gap": "还缺什么"}],'
    ' "missing": [{"requirement": "岗位要求", "suggestion": "补足建议"}]}'
    "约束：只能依据用户给出的能力证据判断，不得编造经历或技能；"
    "有明确证据支撑的归入 matched，只沾边但不足以证明的归入 weak，完全没有依据的归入 missing；"
    "三类数组都不能为 null，没有内容时给空数组。只输出 JSON，不要代码块。"
)


def analyze_gap(jd_text, abilities):
    """把 JD 与已确认能力逐项比对，返回 {summary, matched, weak, missing}。"""
    lines = []
    for i, a in enumerate(abilities[:100], 1):  # 上限 100 条，防止 prompt 过长导致变慢
        desc = (a.get("description") or "").strip()[:150]  # 每条截断，匹配不需要全文
        src = (a.get("source") or "").strip()
        row = f"{i}. {a.get('name', '')}：{desc}"
        if src:
            row += f"（来源：{src}）"
        lines.append(row)
    user = f"岗位描述（JD）：\n{jd_text}\n\n已确认的能力证据：\n" + ("\n".join(lines) or "（无）")
    parsed = _post_json(GAP_PROMPT, user, max_tokens=3000)
    for k in ("matched", "weak", "missing"):
        if not isinstance(parsed.get(k), list):
            parsed[k] = []
    parsed.setdefault("summary", "")
    return parsed


PLAN_PROMPT = (
    "你是技术学习规划师。用户会提供与目标岗位的差距清单（证据较弱项、暂缺项）。"
    "请据此生成分阶段的个性化学习计划，严格只输出一个 JSON 对象："
    '{"stages": [{"stage": "第一阶段：核心短板速查", '
    '"tasks": [{"title": "任务标题", "requirement": "对应差距项", "output": "预期产出"}]}]}'
    "约束：只针对给出的差距项安排任务，不得新增无关内容；阶段数 2~4 个，每阶段 1~4 个任务；"
    "按「先补核心短板，再补基础与工具」排序；requirement 要对应到具体差距项；"
    "output 要具体可验收，如「产出一个 XX 的 Demo 代码」「完成 20 道题并整理一篇笔记」。"
    "只输出 JSON，不要代码块。"
)


def generate_study_plan(report, target_position=""):
    """根据差距报告生成分阶段学习计划，返回 [{"stage","tasks":[...]}]。"""
    def fmt(items, label):
        if not items:
            return ""
        rows = []
        for it in items:
            req = (it.get("requirement") or "").strip()
            if label == "弱":
                extra = (it.get("gap") or "").strip()
            else:
                extra = (it.get("suggestion") or "").strip()
            rows.append(f"- {req}" + (f"（{extra}）" if extra else ""))
        return f"\n【{label}】\n" + "\n".join(rows)

    user = (
        f"目标岗位：{target_position or '技术研发类'}\n"
        + fmt(report.get("weak") or [], "证据较弱项")
        + fmt(report.get("missing") or [], "暂缺项")
    )
    parsed = _post_json(PLAN_PROMPT, user, max_tokens=2500)
    stages = parsed.get("stages")
    if not isinstance(stages, list) or not stages:
        raise RuntimeError("DeepSeek 未返回有效的学习计划，请重试")
    out = []
    for st in stages:
        tasks = st.get("tasks") if isinstance(st, dict) else None
        out.append(
            {
                "stage": str((st or {}).get("stage", "")).strip() or "学习阶段",
                "tasks": [
                    {
                        "title": str(t.get("title", "")).strip(),
                        "requirement": str(t.get("requirement", "")).strip(),
                        "output": str(t.get("output", "")).strip(),
                        "done": False,
                    }
                    for t in (tasks or [])
                    if isinstance(t, dict)
                ],
            }
        )
    return out


QA_PROMPT = (
    "你是求职者的学习助理。用户会提供若干条从其个人笔记中检索到的片段，并提出一个问题。"
    "要求：只依据给出的片段回答，不得使用片段之外的知识，也不得编造；"
    "每条关键结论后用（来源：标题）标注片段出处；"
    "如果片段不足以回答，明确说明「笔记中未找到足够依据」，并指出还需要补充什么。"
    "用中文回答，简洁，可用分点。只输出回答正文。"
)


def answer_from_snippets(question, snippets):
    """基于检索到的笔记片段回答问题，返回纯文本。"""
    body = "\n\n".join(f"【{s['title']}】\n{s['text']}" for s in snippets)
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": QA_PROMPT},
            {"role": "user", "content": f"笔记片段：\n{body}\n\n问题：{question}"},
        ],
        "temperature": 0.2,
        "max_tokens": 1200,
    }
    resp = _post(
        API_URL,
        headers=_auth_headers(),
        json=payload,
        timeout=120,
        trust_env=False,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"DeepSeek 调用失败（{resp.status_code}）：{resp.text[:300]}")
    content = (resp.json()["choices"][0]["message"]["content"] or "").strip()
    if not content:
        raise RuntimeError("DeepSeek 未返回有效结果，请重试")
    return content


QUIZ_PROMPT = (
    "你是一名技术面试官。用户会提供其个人笔记的若干片段，请据此出题，检验对方是否真正掌握。"
    "严格只输出一个 JSON 对象："
    '{"questions": [{"question": "题目", "reference": "参考答案要点", "source": "出自哪个片段标题"}]}'
    "要求：只考片段里出现过的内容；题目要具体、可回答，避免「请谈谈你对XX的理解」这类空泛问法；"
    "难度以考察要点是否掌握为主；每题参考答案 2~4 个要点。只输出 JSON。"
)


def generate_quiz(snippets, count=5):
    """根据笔记片段出题，返回 [{"question","reference","source"}]。"""
    body = "\n\n".join(f"【{s['title']}】\n{s['text']}" for s in snippets)
    user = f"笔记片段：\n{body}\n\n请出 {count} 道题。"
    parsed = _post_json(QUIZ_PROMPT, user, max_tokens=2000)
    qs = parsed.get("questions")
    if not isinstance(qs, list) or not qs:
        raise RuntimeError("未能生成题目，请重试")
    out = []
    for q in qs[:count]:
        if not isinstance(q, dict):
            continue
        out.append(
            {
                "question": str(q.get("question", "")).strip(),
                "reference": str(q.get("reference", "")).strip(),
                "source": str(q.get("source", "")).strip(),
            }
        )
    if not out:
        raise RuntimeError("未能生成题目，请重试")
    return out


GRADE_PROMPT = (
    "你是一名技术面试官，正在批改求职者对一道题的回答。"
    "严格只输出一个 JSON 对象："
    '{"score": 0, "comment": "总体评价", "correct": ["答对的要点"], "missing": ["遗漏或答错的要点"]}'
    "约束：score 为 0~100 的整数，按参考答案要点的覆盖度与准确度打分；"
    "回答正确但表述不同也算对；答错或概念混淆要指出；comment 用中文、80 字以内、具体。"
    "只输出 JSON。"
)


def grade_answer(question, answer, reference):
    """批改一道题的回答，返回 {score, comment, correct, missing}。"""
    user = f"题目：{question}\n参考答案要点：{reference or '（无）'}\n求职者的回答：{answer}"
    parsed = _post_json(GRADE_PROMPT, user, max_tokens=800)
    try:
        score = int(parsed.get("score", 0))
    except (TypeError, ValueError):
        score = 0
    parsed["score"] = max(0, min(100, score))
    for k in ("correct", "missing"):
        if not isinstance(parsed.get(k), list):
            parsed[k] = []
    parsed.setdefault("comment", "")
    return parsed


INTERVIEW_FOCUS = {
    "project": "项目深挖",
    "fundamentals": "专业基础",
    "behavioral": "综合行为面",
}


def _format_interview_abilities(abilities):
    lines = []
    for i, a in enumerate((abilities or [])[:100], 1):
        name = str(a.get("name", "")).strip()
        kind = str(a.get("kind", "skill")).strip()
        desc = str(a.get("description", "")).strip()[:240]
        source = str(a.get("source", "")).strip()
        row = f"{i}. [{kind}] {name}：{desc}"
        if source:
            row += f"（来源：{source}）"
        lines.append(row)
    return "\n".join(lines) or "（无）"


def generate_interview_question(
    jd_text,
    target_position,
    focus,
    abilities,
    previous_turns=None,
    followup_context=None,
):
    """生成一道主问题或追问，返回 {"question", "evidence"}。"""
    focus_label = INTERVIEW_FOCUS.get(focus, "专业基础")
    ability_text = _format_interview_abilities(abilities)
    previous = previous_turns or []
    previous_text = ""
    if previous:
        rows = []
        for t in previous:
            row = f"- {t.get('question', '')}"
            gaps = ((t.get("evaluation") or {}).get("gaps") or [])
            if gaps:
                row += f"；未覆盖：{'、'.join(str(g) for g in gaps[:3])}"
            rows.append(row)
        previous_text = "\n已经问过的问题（不要重复）：\n" + "\n".join(rows)

    if followup_context:
        context = (
            f"\n上一题：{followup_context.get('question', '')}"
            f"\n求职者回答：{followup_context.get('answer', '')}"
            f"\n本轮反馈：{json.dumps(followup_context.get('evaluation') or {}, ensure_ascii=False)}"
            "\n请模拟面试官针对回答中的薄弱点继续深挖，只生成一道追问。"
        )
    else:
        context = "\n请生成下一道主问题。"

    prompt = (
        "你是一名技术面试官，正在根据目标 JD 和求职者已确认的能力证据进行模拟面试。"
        "只能依据给出的 JD、能力证据和已有回答出题，不得编造候选人的项目、奖项或经历。"
        f"本次考察重点：{focus_label}。"
        "项目深挖重点考察个人职责、技术取舍、难点和结果；专业基础重点考察原理、场景和边界；"
        "综合行为面用具体经历考察协作、冲突、失败复盘和学习能力。"
        "题目要具体、一次只问一个核心问题，避免求职者用一句套话回答。"
        "严格只输出 JSON 对象："
        '{"question": "题目正文", "evidence": ["本题使用的已确认能力名称"]}'
        "evidence 只能填写输入中出现的能力名称。"
    )
    user = (
        f"目标岗位：{target_position}\n\n"
        f"岗位 JD：\n{jd_text}\n\n"
        f"已确认能力证据：\n{ability_text}"
        f"{previous_text}{context}"
    )
    parsed = _post_json(prompt, user, max_tokens=1200)
    question = str(parsed.get("question", "")).strip()
    if not question:
        raise RuntimeError("模型未生成有效的面试题，请重试")
    evidence = parsed.get("evidence")
    if not isinstance(evidence, list):
        evidence = []
    allowed_names = {
        str(a.get("name", "")).strip()
        for a in (abilities or [])
        if str(a.get("name", "")).strip()
    }
    return {
        "question": question,
        "evidence": [
            str(x).strip()
            for x in evidence
            if str(x).strip() in allowed_names
        ],
    }


def evaluate_interview_answer(
    question,
    answer,
    jd_text,
    target_position,
    focus,
    abilities,
):
    """点评一道面试回答，返回分数、亮点、缺失点、参考回答和追问建议。"""
    focus_label = INTERVIEW_FOCUS.get(focus, "专业基础")
    prompt = (
        "你是一名严格但有建设性的技术面试官。请结合目标岗位、JD 和候选人的能力证据，"
        "点评其对当前面试题的回答。不得编造候选人没有提供的经历。"
        "严格只输出 JSON 对象："
        '{"score": 0, "rating": "优秀|良好|一般|待提升", '
        '"highlights": ["回答亮点"], "gaps": ["缺失或错误的点"], '
        '"reference_answer": "优化后的参考回答", "should_followup": false}'
        "score 为 0~100；reference_answer 要紧扣原题并给出可学习的结构；"
        "回答过浅、明显回避问题或关键依据不足时将 should_followup 设为 true。"
    )
    user = (
        f"目标岗位：{target_position}\n"
        f"考察重点：{focus_label}\n\n"
        f"岗位 JD：\n{jd_text}\n\n"
        f"候选人能力证据：\n{_format_interview_abilities(abilities)}\n\n"
        f"面试题：{question}\n\n"
        f"候选人回答：{answer}"
    )
    parsed = _post_json(prompt, user, max_tokens=1800)
    try:
        score = int(parsed.get("score", 0))
    except (TypeError, ValueError):
        score = 0
    score = max(0, min(100, score))
    rating = str(parsed.get("rating", "")).strip()
    if rating not in {"优秀", "良好", "一般", "待提升"}:
        rating = (
            "优秀" if score >= 85
            else "良好" if score >= 70
            else "一般" if score >= 50
            else "待提升"
        )
    for key in ("highlights", "gaps"):
        if not isinstance(parsed.get(key), list):
            parsed[key] = []
        parsed[key] = [str(x).strip() for x in parsed[key] if str(x).strip()]
    return {
        "score": score,
        "rating": rating,
        "highlights": parsed["highlights"],
        "gaps": parsed["gaps"],
        "reference_answer": str(parsed.get("reference_answer", "")).strip(),
        "should_followup": bool(parsed.get("should_followup", False)),
    }


def generate_interview_report(target_position, jd_text, focus, turns):
    """根据完整面试对话生成综合复盘。"""
    focus_label = INTERVIEW_FOCUS.get(focus, "专业基础")
    transcript = []
    scores = []
    for t in turns:
        ev = t.get("evaluation") or {}
        if isinstance(ev.get("score"), (int, float)):
            scores.append(float(ev["score"]))
        label = "追问" if t.get("kind") == "followup" else "主问题"
        transcript.append(
            f"【{label} {t.get('position', '')}】{t.get('question', '')}\n"
            f"回答：{t.get('answer', '')}\n"
            f"评分：{ev.get('score', '')}；缺失点：{'、'.join(str(x) for x in ev.get('gaps', []))}"
        )

    prompt = (
        "你是一名技术面试负责人。请根据本次完整面试的问答和逐题点评生成综合复盘。"
        "严格只输出 JSON 对象："
        '{"overall_score": 0, "summary": "总评", '
        '"strengths": ["优势项"], '
        '"weaknesses": [{"title": "薄弱主题", "detail": "暴露出的问题", '
        '"suggestion": "可执行的学习建议"}]}'
        "overall_score 为 0~100 整数；优势和薄弱项要来自实际回答，不得编造；"
        "薄弱项控制在 2~6 条，每条建议要能直接转成学习任务。"
    )
    user = (
        f"目标岗位：{target_position}\n"
        f"考察重点：{focus_label}\n"
        f"岗位 JD：\n{jd_text}\n\n"
        "本次面试记录：\n" + "\n\n".join(transcript)
    )
    parsed = _post_json(prompt, user, max_tokens=2200)
    try:
        overall = int(parsed.get("overall_score", 0))
    except (TypeError, ValueError):
        overall = 0
    if overall <= 0 and scores:
        overall = round(sum(scores) / len(scores))
    overall = max(0, min(100, overall))

    strengths = parsed.get("strengths")
    if not isinstance(strengths, list):
        strengths = []
    strengths = [str(x).strip() for x in strengths if str(x).strip()]

    weaknesses = []
    for item in parsed.get("weaknesses") or []:
        if not isinstance(item, dict):
            continue
        weakness = {
            "title": str(item.get("title", "")).strip(),
            "detail": str(item.get("detail", "")).strip(),
            "suggestion": str(item.get("suggestion", "")).strip(),
        }
        if weakness["title"]:
            weaknesses.append(weakness)
    return {
        "overall_score": overall,
        "summary": str(parsed.get("summary", "")).strip(),
        "strengths": strengths,
        "weaknesses": weaknesses,
    }
