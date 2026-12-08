# ORM 模型:与 schema.sql 五张表一一映射
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.connection import Base


class Job(Base):
    """岗位主表:基础资格信息。"""
    __tablename__ = "job"

    job_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    job_name: Mapped[str] = mapped_column(String(64), nullable=False)
    direction: Mapped[str | None] = mapped_column(String(32))
    city: Mapped[str | None] = mapped_column(String(32))
    org_type: Mapped[str | None] = mapped_column(String(32))
    org_name: Mapped[str | None] = mapped_column(String(64))
    description: Mapped[str | None] = mapped_column(Text)
    education: Mapped[str | None] = mapped_column(String(16))
    major: Mapped[str | None] = mapped_column(String(32))
    political: Mapped[str | None] = mapped_column(String(32))
    experience: Mapped[int | None] = mapped_column(Integer)
    updated_at: Mapped[date | None] = mapped_column(Date)
    data_attr: Mapped[str | None] = mapped_column(String(32))
    remark: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(16), default="valid")


class TagDict(Base):
    """标签字典:全系统唯一取值口径。"""
    __tablename__ = "tag_dict"

    tag_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    tag_name: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str | None] = mapped_column(String(32))
    value_type: Mapped[str | None] = mapped_column(String(16))
    value_form: Mapped[str | None] = mapped_column(String(8))
    allowed_values: Mapped[str | None] = mapped_column(Text)
    match_rule: Mapped[str | None] = mapped_column(String(32))
    source: Mapped[str | None] = mapped_column(String(64))
    note: Mapped[str | None] = mapped_column(Text)


class JobTag(Base):
    """岗位-标签关联长表:一行一条岗位标签;缺失标签即无此行。"""
    __tablename__ = "job_tag"

    job_id: Mapped[str] = mapped_column(
        String(16), ForeignKey("job.job_id"), primary_key=True
    )
    tag_id: Mapped[str] = mapped_column(
        String(16), ForeignKey("tag_dict.tag_id"), primary_key=True
    )
    tag_value: Mapped[str | None] = mapped_column(String(32))
    evidence: Mapped[str | None] = mapped_column(Text)


class KnowledgeBase(Base):
    """知识库:岗位说明 + ALL 通用业务规则。"""
    __tablename__ = "knowledge_base"

    kb_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    job_id: Mapped[str | None] = mapped_column(String(16))
    kb_type: Mapped[str | None] = mapped_column(String(16))
    title: Mapped[str | None] = mapped_column(String(128))
    content: Mapped[str | None] = mapped_column(Text)
    restriction: Mapped[str | None] = mapped_column(Text)


class UserPreference(Base):
    """用户偏好会话:跨轮次保存已识别标签。"""
    __tablename__ = "user_preference"

    session_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    tag_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    tag_value: Mapped[str | None] = mapped_column(String(64))
    condition_type: Mapped[str | None] = mapped_column(String(16))
    source_text: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime)
