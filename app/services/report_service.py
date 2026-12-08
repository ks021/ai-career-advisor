# 规划报告:意向标签 + 推荐清单 + 匹配依据 + 待确认问题 + 建议
from app.db.connection import SessionLocal
from app.models.models import TagDict
from app.services.tag_service import get_preferences
from app.services.match_service import match_jobs

HARD_TAGS = ["T001", "T002", "T003"]
SOFT_KEY_TAGS = ["T004", "T005", "T008", "T013"]


def _tag_names(db):
    """tag_id → 标签名称 映射。"""
    return {t.tag_id: t.tag_name for t in db.query(TagDict).all()}


def build_report(session_id, db):
    names = _tag_names(db)
    prefs = get_preferences(session_id, db)
    result = match_jobs(session_id, db)
    matched = result["matched"]

    # 1. 意向标签
    intent_tags = [
        {
            "tag_id": tid,
            "tag_name": names.get(tid, tid),
            "tag_value": p["tag_value"].replace("|", "、"),
            "condition_type": p["condition_type"],
            "source_text": p["source_text"],
        }
        for tid, p in prefs.items()
    ]

    # 2. 推荐清单(含命中理由与资格提示)
    recommendations = [
        {
            "job_id": m["job_id"],
            "job_name": m["job_name"],
            "city": m["city"],
            "direction": m["direction"],
            "org_name": m["org_name"],
            "score": m["score"],
            "reasons": m["hard_reasons"] + m["soft_matches"],
            "reference_notes": m["reference_notes"],
        }
        for m in matched
    ]

    # 3. 匹配依据(口径说明)
    match_basis = (
        "硬条件:仅按你明确限定的地区、职业方向、出差上限过滤,未提及不作限制;"
        "软偏好:稳定性、群众接触、收入、节奏、加班等用于排序,不一票否决;"
        "学历、经验、政治面貌、专业仅作资格参考提示,不作剔除条件。"
    )

    # 4. 待确认问题:尚未明确的硬条件 + 关键软偏好
    pending = []
    for tid in HARD_TAGS:
        if tid not in prefs:
            pending.append(f"是否限定{names.get(tid, tid)}?")
    for tid in SOFT_KEY_TAGS:
        if tid not in prefs:
            pending.append(f"对{names.get(tid, tid)}有无偏好?")

    # 5. 建议(规则模板生成)
    if not recommendations:
        advice = "当前没有同时满足硬条件的岗位,建议放宽地区/方向/出差上限,或补充更多偏好后再匹配。"
    else:
        advice = (
            f"共匹配到 {len(recommendations)} 个岗位,优先查看评分靠前的岗位;"
            "学历、经验、政治面貌、专业等资格信息仅作参考,实际报考资格需另行核实。"
        )

    return {
        "session_id": session_id,
        "intent_tags": intent_tags,
        "recommendations": recommendations,
        "match_basis": match_basis,
        "pending_questions": pending,
        "advice": advice,
    }
