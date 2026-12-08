# AI 咨询:基于知识库讲解岗位、生成追问;禁止编造工资/编制/晋升
from app.db.connection import SessionLocal
from app.models.models import Job, KnowledgeBase, TagDict
from app.services.llm_client import chat
from app.services.tag_service import get_preferences


def _load_context(job_id, db):
    """取岗位专属资料 + ALL 通用规则,拼成讲解上下文。"""
    docs = db.query(KnowledgeBase).filter(
        KnowledgeBase.job_id.in_([job_id, "ALL"])
    ).all()
    blocks = []
    for d in docs:
        blocks.append(f"【{d.title or d.kb_id}】{d.content or ''}")
    return "\n".join(blocks)


def _load_restrictions(job_id, db):
    """汇总使用限制(岗位资料 + 通用规则)。"""
    docs = db.query(KnowledgeBase).filter(
        KnowledgeBase.job_id.in_([job_id, "ALL"])
    ).all()
    return [d.restriction for d in docs if d.restriction]

# 与报告口径一致:需要优先明确的硬条件 + 关键软偏好
HARD_TAGS = ["T001", "T002", "T003"]
SOFT_KEY_TAGS = ["T004", "T005", "T008", "T013"]


def _pending_names(prefs, db):
    """返回用户尚未明确的关键偏好标签名称列表。"""
    names = {t.tag_id: t.tag_name for t in db.query(TagDict).all()}
    pending = []
    for tid in HARD_TAGS + SOFT_KEY_TAGS:
        if tid not in prefs:
            pending.append(names.get(tid, tid))
    return pending


def explain_job(job_id, db):
    job = db.query(Job).filter_by(job_id=job_id).first()
    if job is None:
        return {"error": "岗位不存在"}

    context = _load_context(job_id, db)
    restrictions = _load_restrictions(job_id, db)

    system = (
        "你是职业规划咨询顾问。只能依据下面的知识库资料讲解岗位,不得引入资料外的信息。"
        "资料未提及的具体年薪、编制待遇、晋升概率、竞争比等,一律回答'资料未提供',不得编造或承诺。\n"
        "使用限制:" + "；".join(restrictions)
    )
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": (
            f"岗位:{job.job_name}({job.job_id})\n"
            f"知识库资料:\n{context}\n\n"
            "请用通俗语言讲解这个岗位的工作内容、特点和适配方向,200 字以内。"
        )},
    ]
    answer = chat(messages, temperature=0.3)
    return {"job_id": job_id, "job_name": job.job_name, "answer": answer}


def suggest_followups(job_id, db, answer="", session_id=None):
    context = _load_context(job_id, db)

    gap_text = ""
    if session_id:
        prefs = get_preferences(session_id, db)
        pending = _pending_names(prefs, db)
        if pending:
            gap_text = (
                "用户目前尚未明确的偏好:" + "、".join(pending)
                + "。追问优先围绕这些缺口,结合岗位特点提出。"
            )

    messages = [
        {"role": "system", "content": "你是职业规划咨询顾问,根据岗位资料和用户尚未明确的偏好,提出 1-2 个帮助用户进一步明确需求的追问,问题具体、简短,每行一个。"},
        {"role": "user", "content": f"岗位资料:\n{context}\n\n已讲解:{answer}\n{gap_text}\n请给出 1-2 个追问。"},
    ]
    raw = chat(messages, temperature=0.4)
    followups = [
        line.strip(" -0123456789.、")
        for line in raw.splitlines() if line.strip()
    ]
    return {"job_id": job_id, "followups": followups[:2]}
