# 岗位匹配:硬条件过滤 + 软偏好打分排序 + 资格参考提示(不一票否决)
from app.db.connection import SessionLocal
from app.models.models import Job, JobTag
from app.services.tag_service import get_preferences

# 出差等级:无=0 < 偶尔=1 < 频繁=2,岗位等级不能超过用户上限
TRAVEL_LEVEL = {"无": 0, "偶尔": 1, "频繁": 2}

# 软偏好有序档位(低→高),用于算距离;距离越近分越高
SOFT_ORDER = {
    "T004": ["低", "中", "高"],
    "T005": ["少", "中", "多"],
    "T006": ["紧张", "一般", "规律"],
    "T007": ["外勤", "混合", "办公室"],
    "T008": ["中等", "中上", "较高"],
    "T009": ["少", "中", "多"],
    "T010": ["平稳", "一般", "较大"],
    "T011": ["少", "中", "多"],
    "T013": ["经常", "偶尔", "少"],
    "T014": ["高", "中", "低"],
    "T015": ["县域", "近郊", "主城区"],
    "T016": ["低", "中", "高"],
}

REFERENCE_TAGS = {"T017", "T018", "T019", "T020"}


def _tags_of_job(db, job_id):
    """取某岗位的标签字典:{tag_id: tag_value}。"""
    rows = db.query(JobTag).filter_by(job_id=job_id).all()
    return {r.tag_id: r.tag_value for r in rows}


def _hard_pass(job, tags, prefs):
    """硬条件过滤:返回(是否通过, 命中理由)。"""
    reasons = []
    passed = True

    # T001 意向地区(可多值,岗位城市落在任一意向即通过)
    if "T001" in prefs:
        want_cities = [v for v in prefs["T001"]["tag_value"].split("|") if v]
        if job.city not in want_cities:
            passed = False
        else:
            reasons.append(f"意向地区匹配:{job.city}")

    # T002 职业方向(可多值,岗位方向落在任一意向即通过)
    if "T002" in prefs:
        want_dirs = [v for v in prefs["T002"]["tag_value"].split("|") if v]
        if job.direction not in want_dirs:
            passed = False
        else:
            reasons.append(f"职业方向匹配:{job.direction}")

    # T003 出差上限:岗位等级 ≤ 用户上限;岗位出差未知则不淘汰
    if "T003" in prefs:
        limit = TRAVEL_LEVEL.get(prefs["T003"]["tag_value"])
        job_travel = tags.get("T003")
        if limit is not None and job_travel is not None:
            if TRAVEL_LEVEL.get(job_travel, 99) > limit:
                passed = False
            else:
                reasons.append(f"出差符合上限:{job_travel}")

    return passed, reasons


def _soft_score(tags, prefs):
    """软偏好打分:返回(总分, 匹配理由列表)。"""
    score = 0
    matches = []
    for tid, pref in prefs.items():
        if pref["condition_type"] != "soft":
            continue
        job_val = tags.get(tid)
        if job_val is None:
            continue  # 岗位标签缺失按未知,不扣分

        want_val = pref["tag_value"]

        # T012 是类目枚举,非有序,相等才加分
        if tid == "T012":
            if job_val == want_val:
                score += 2
                matches.append(f"工作内容类型一致:{job_val}")
            continue

        order = SOFT_ORDER.get(tid)
        if order and want_val in order and job_val in order:
            dist = abs(order.index(job_val) - order.index(want_val))
            add = max(0, 2 - dist)  # 同档+2,相邻+1,隔两档+0
            score += add
            if add > 0:
                matches.append(f"{tid} 接近偏好(岗位:{job_val}/期望:{want_val})")

    return score, matches


def _reference_notes(job, tags, prefs):
    """资格参考:只提示对照,不参与淘汰。"""
    notes = []
    name_map = {"T017": "学历", "T018": "经验年限", "T019": "政治面貌", "T020": "专业"}
    for tid in REFERENCE_TAGS:
        if tid not in prefs:
            continue
        want = prefs[tid]["tag_value"]
        job_val = tags.get(tid)
        notes.append(f"{name_map[tid]}参考:期望{want},岗位要求{job_val or '未知'}(仅提示,不剔除)")
    return notes


def match_jobs(session_id, db, top_n=10):
    prefs = get_preferences(session_id, db)
    jobs = db.query(Job).filter(Job.status == "valid").all()

    matched = []
    for job in jobs:
        tags = _tags_of_job(db, job.job_id)
        passed, hard_reasons = _hard_pass(job, tags, prefs)
        if not passed:
            continue

        score, soft_matches = _soft_score(tags, prefs)
        notes = _reference_notes(job, tags, prefs)

        matched.append({
            "job_id": job.job_id,
            "job_name": job.job_name,
            "direction": job.direction,
            "city": job.city,
            "org_name": job.org_name,
            "description": job.description,
            "score": score,
            "hard_reasons": hard_reasons,
            "soft_matches": soft_matches,
            "reference_notes": notes,
            "tags": tags,
        })

    # 按软偏好总分降序
    matched.sort(key=lambda x: x["score"], reverse=True)
    return {"total": len(matched), "matched": matched[:top_n]}
