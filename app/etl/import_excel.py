# ETL:读取测试数据.xlsx,清洗后入库
from openpyxl import load_workbook

from app.config import settings
from app.db.connection import SessionLocal
from app.models.models import Job, TagDict, JobTag, KnowledgeBase
from datetime import datetime, date


# ---------- 小工具:按表头名定位列、取单元格并去空格 ----------
def _header_map(ws, header_row):
    """把表头行读成 {列名: 列号},列号从 1 开始。"""
    col_map = {}
    for c in range(1, ws.max_column + 1):
        name = ws.cell(row=header_row, column=c).value
        if name is not None:
            col_map[str(name).strip()] = c
    return col_map


def _get(ws, row, col_map, col_name):
    """按列名取值;字符串统一去首尾空格;空值归一为 None。"""
    col = col_map.get(col_name)
    if col is None:
        return None
    value = ws.cell(row=row, column=col).value
    if isinstance(value, str):
        value = value.strip()
    return value if value not in (None, "") else None

def _to_date(value):
    """把字符串 / 日期对象统一转成 date;解析不了返回 None。"""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


# ---------- 1. 标签字典 ----------
def import_tag_dict(db):
    wb = load_workbook(settings.DATA_FILE, data_only=True)
    ws = wb["标签字典"]
    col_map = _header_map(ws, header_row=4)  # 前 3 行是标题/说明/空行,表头在第 4 行

    count = 0
    for r in range(5, ws.max_row + 1):  # 数据从第 5 行开始
        tag_id = _get(ws, r, col_map, "标签ID")
        if tag_id is None:
            continue
        db.add(TagDict(
            tag_id=tag_id,
            tag_name=_get(ws, r, col_map, "标签名称"),
            category=_get(ws, r, col_map, "画像分类"),
            value_type=_get(ws, r, col_map, "数据类型"),
            value_form=_get(ws, r, col_map, "值形式"),
            allowed_values=_get(ws, r, col_map, "允许值（|分隔）"),
            match_rule=_get(ws, r, col_map, "匹配规则分类"),
            source=_get(ws, r, col_map, "岗位数据取值来源"),
            note=_get(ws, r, col_map, "业务解释与未知值规则"),
        ))
        count += 1
    print(f"标签字典入库 {count} 条")
    return count

# ---------- 2. 岗位主表 ----------
def import_jobs(db):
    wb = load_workbook(settings.DATA_FILE, data_only=True)
    ws = wb["岗位原始数据"]
    col_map = _header_map(ws, header_row=1)  # 岗位表表头在第 1 行

    seen = set()          # 已见岗位ID,用于去重
    job_count = 0
    derived_count = 0

    for r in range(2, ws.max_row + 1):
        job_id = _get(ws, r, col_map, "岗位ID")
        if job_id is None:
            continue
        if job_id in seen:        # P006 重复:跳过第二条
            continue
        seen.add(job_id)

        city = _get(ws, r, col_map, "工作城市")
        direction = _get(ws, r, col_map, "所属方向")
        education = _get(ws, r, col_map, "学历要求")
        major = _get(ws, r, col_map, "专业要求")
        political = _get(ws, r, col_map, "政治面貌要求")
        experience_raw = _get(ws, r, col_map, "经验年限要求")

        # 缺城市 → 异常岗位,不进匹配集;其余正常
        status = "abnormal" if city is None else "valid"

        db.add(Job(
            job_id=job_id,
            job_name=_get(ws, r, col_map, "岗位名称"),
            direction=direction,
            city=city,
            org_type=_get(ws, r, col_map, "单位类型"),
            org_name=_get(ws, r, col_map, "模拟单位名称"),
            description=_get(ws, r, col_map, "工作内容描述"),
            education=education,
            major=major,
            political=political,
            experience=int(experience_raw) if experience_raw is not None else None,
            updated_at=_to_date(_get(ws, r, col_map, "更新时间")),
            data_attr=_get(ws, r, col_map, "数据属性"),
            remark=_get(ws, r, col_map, "备注"),
            status=status,
        ))
        job_count += 1

        # 派生主数据标签:岗位标签 sheet 里缺这 6 项,从岗位主数据生成
        derived = [
            ("T001", city),        # 意向地区 ← 工作城市
            ("T002", direction),   # 职业方向 ← 所属方向
            ("T017", education),   # 学历要求
            ("T018", str(experience_raw) if experience_raw is not None else None),  # 经验年限
            ("T019", political),   # 政治面貌
            ("T020", major),       # 专业要求
        ]
        for tag_id, tag_value in derived:
            if tag_value is None:
                continue  # 缺失按未知,不补默认值
            db.add(JobTag(
                job_id=job_id,
                tag_id=tag_id,
                tag_value=tag_value,
                evidence="来自岗位主数据",
            ))
            derived_count += 1

    print(f"岗位入库 {job_count} 条,派生标签 {derived_count} 条")
    return job_count

# ---------- 3. 岗位标签长表 ----------
def import_job_tags(db):
    wb = load_workbook(settings.DATA_FILE, data_only=True)
    ws = wb["岗位标签"]
    col_map = _header_map(ws, header_row=4)  # 表头在第 4 行

    count = 0
    seen = set()  # (岗位ID, 标签ID) 组合主键,防止重复插入

    for r in range(5, ws.max_row + 1):  # 数据从第 5 行开始
        job_id = _get(ws, r, col_map, "岗位ID")
        tag_id = _get(ws, r, col_map, "标签ID")
        if job_id is None or tag_id is None:
            continue

        key = (job_id, tag_id)
        if key in seen:
            continue
        seen.add(key)

        db.add(JobTag(
            job_id=job_id,
            tag_id=tag_id,
            tag_value=_get(ws, r, col_map, "岗位标签值"),
            evidence=_get(ws, r, col_map, "标签事实依据"),
        ))
        count += 1

    print(f"岗位标签入库 {count} 条")
    return count

# ---------- 4. 知识库 ----------
def import_knowledge(db):
    wb = load_workbook(settings.DATA_FILE, data_only=True)
    ws = wb["知识库资料"]
    col_map = _header_map(ws, header_row=1)  # 表头在第 1 行

    count = 0
    for r in range(2, ws.max_row + 1):  # 数据从第 2 行开始
        kb_id = _get(ws, r, col_map, "资料ID")
        if kb_id is None:
            continue
        db.add(KnowledgeBase(
            kb_id=kb_id,
            job_id=_get(ws, r, col_map, "关联岗位ID"),
            kb_type=_get(ws, r, col_map, "资料类型"),
            title=_get(ws, r, col_map, "资料标题"),
            content=_get(ws, r, col_map, "资料正文（可用于知识库检索）"),
            restriction=_get(ws, r, col_map, "使用限制"),
        ))
        count += 1

    print(f"知识库入库 {count} 条")
    return count


# ---------- 主流程 ----------
def run_import():
    db = SessionLocal()
    try:
        # 清表顺序:子表先删,避免外键约束报错
        db.query(JobTag).delete()
        db.query(KnowledgeBase).delete()
        db.query(Job).delete()
        db.query(TagDict).delete()
        db.commit()

        # 每类提交一次:保证父表(字典/岗位)先落库,满足 MySQL 外键约束
        import_tag_dict(db)
        db.commit()

        import_jobs(db)
        db.commit()

        import_job_tags(db)
        db.commit()

        import_knowledge(db)
        db.commit()
        print("导入完成")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_import()

