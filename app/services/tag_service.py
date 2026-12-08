# 标签抽取:从对话文本识别偏好标签,多轮更新覆盖,保留原话依据
import json
from datetime import datetime

from app.db.connection import SessionLocal
from app.models.models import TagDict, UserPreference
from app.services.llm_client import chat

# 允许多意向(集合)的标签:可接受多个城市/方向;其余标签为单值,后说覆盖先说
MULTI_VALUE_TAGS = {"T001", "T002"}

def _condition_type(match_rule):
    """把字典里的中文分类映射成 hard/soft/reference。"""
    if match_rule and "硬条件" in match_rule:
        return "hard"
    if match_rule and "资格参考" in match_rule:
        return "reference"
    return "soft"


def _load_catalog(db):
    """读出标签目录:{tag_id: {name, allowed, condition_type}}。"""
    catalog = {}
    for t in db.query(TagDict).all():
        catalog[t.tag_id] = {
            "name": t.tag_name,
            "allowed": t.allowed_values or "",
            "condition_type": _condition_type(t.match_rule),
        }
    return catalog


def _build_system_prompt(catalog):
    lines = ["你是职业规划需求抽取助手。从用户对话中识别其明确表达的岗位偏好标签。"]
    lines.append("标签目录(tag_id | 名称 | 允许值):")
    for tid, info in catalog.items():
        lines.append(f"- {tid} {info['name']} 允许值: {info['allowed']}")
    lines.append("规则:")
    lines.append("1. 只抽取用户明确说过的偏好;未提及的标签不要猜测、不要补默认值。")
    lines.append("2. tag_value 必须取自对应允许值;用户表述不在允许值内时,不要硬套。")
    lines.append("3. source_text 必须是用户原话片段,作为依据。")
    lines.append("4. 输出严格 JSON: {\"preferences\": [{\"tag_id\": \"\", \"tag_value\": \"\", \"source_text\": \"\"}]}")
    lines.append("5. 意向地区(T001)、职业方向(T002)若用户提到多个可接受选项,tag_value 用 | 分隔列出,例如 成都|重庆;其余标签只取一个值。")
    return "\n".join(lines)


def _parse_preferences(raw):
    """容错解析模型返回的 JSON,去掉可能的 ```json 围栏。"""
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    data = json.loads(text)
    return data.get("preferences", [])

def _merge_values(old, new, multi):
    """多值标签并入去重;单值标签直接覆盖。new 本身也可能含 | 分隔。"""
    if not multi:
        return new
    vals = [v for v in (old or "").split("|") if v]
    for v in (new or "").split("|"):
        if v and v not in vals:
            vals.append(v)
    return "|".join(vals)


def extract_and_save(session_id, text, db):
    """抽取本轮偏好并落库;同会话同标签存在则覆盖(多轮修正)。"""
    catalog = _load_catalog(db)

    messages = [
        {"role": "system", "content": _build_system_prompt(catalog)},
        {"role": "user", "content": f"本轮对话: {text}"},
    ]
    raw = chat(messages, temperature=0.1, json_mode=True)
    preferences = _parse_preferences(raw)

    saved = []
    for item in preferences:
        tag_id = item.get("tag_id")
        tag_value = item.get("tag_value")
        source_text = item.get("source_text")
        if tag_id not in catalog or tag_value is None:
            continue

        existing = db.query(UserPreference).filter_by(
            session_id=session_id, tag_id=tag_id
        ).first()
        if existing:
            # 多意向标签并入去重;档位偏好单值覆盖
            multi = tag_id in MULTI_VALUE_TAGS
            existing.tag_value = _merge_values(existing.tag_value, tag_value, multi)
            if multi and existing.source_text and source_text and source_text not in existing.source_text:
                existing.source_text = existing.source_text + "；" + source_text
            else:
                existing.source_text = source_text
            existing.condition_type = catalog[tag_id]["condition_type"]
            existing.updated_at = datetime.now()

        else:
            db.add(UserPreference(
                session_id=session_id,
                tag_id=tag_id,
                tag_value=tag_value,
                condition_type=catalog[tag_id]["condition_type"],
                source_text=source_text,
                updated_at=datetime.now(),
            ))
        saved.append({"tag_id": tag_id, "tag_value": tag_value})

    db.commit()
    return saved


def get_preferences(session_id, db):
    """返回当前会话全部标签:{tag_id: {tag_value, condition_type, source_text}}。"""
    rows = db.query(UserPreference).filter_by(session_id=session_id).all()
    return {
        r.tag_id: {
            "tag_value": r.tag_value,
            "condition_type": r.condition_type,
            "source_text": r.source_text,
        }
        for r in rows
    }
