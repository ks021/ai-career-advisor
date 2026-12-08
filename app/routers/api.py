# HTTP 接口:对话提交、查标签、匹配、报告、岗位讲解与岗位增改查
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.connection import get_db
from app.models.models import Job, JobTag
from app.services.tag_service import extract_and_save, get_preferences
from app.services.match_service import match_jobs
from app.services.report_service import build_report
from app.services.ai_service import explain_job, suggest_followups

router = APIRouter(prefix="/api", tags=["career"])


class ChatRequest(BaseModel):
    session_id: str
    text: str


class JobBase(BaseModel):
    direction: str | None = None
    city: str | None = None
    org_type: str | None = None
    org_name: str | None = None
    description: str | None = None
    education: str | None = None
    major: str | None = None
    political: str | None = None
    experience: int | None = None
    remark: str | None = None


class JobCreate(JobBase):
    # 新增时主键和名称必填
    job_id: str
    job_name: str


class JobUpdate(JobBase):
    # 修改时所有字段都可选,只传要改的
    pass



@router.post("/chat")
def chat(req: ChatRequest, db: Session = Depends(get_db)):
    saved = extract_and_save(req.session_id, req.text, db)
    return {"saved": saved, "preferences": get_preferences(req.session_id, db)}


@router.get("/preferences/{session_id}")
def preferences(session_id: str, db: Session = Depends(get_db)):
    return get_preferences(session_id, db)


@router.get("/match/{session_id}")
def match(session_id: str, db: Session = Depends(get_db)):
    return match_jobs(session_id, db)


@router.get("/report/{session_id}")
def report(session_id: str, db: Session = Depends(get_db)):
    return build_report(session_id, db)


@router.get("/job/{job_id}/explain")
def explain(job_id: str, session_id: str | None = None, db: Session = Depends(get_db)):
    exp = explain_job(job_id, db)
    if "error" in exp:
        return exp
    fu = suggest_followups(job_id, db, exp.get("answer", ""), session_id=session_id)
    return {**exp, "followups": fu["followups"]}

def _job_dict(job: Job):
    """把岗位 ORM 对象序列化成接口返回字典。"""
    return {
        "job_id": job.job_id,
        "job_name": job.job_name,
        "direction": job.direction,
        "city": job.city,
        "org_type": job.org_type,
        "org_name": job.org_name,
        "description": job.description,
        "education": job.education,
        "major": job.major,
        "political": job.political,
        "experience": job.experience,
        "remark": job.remark,
        "status": job.status,
    }


@router.post("/jobs")
def create_job(req: JobCreate, db: Session = Depends(get_db)):

    # 新增前先查重,主键重复返回 409
    exists = db.query(Job).filter_by(job_id=req.job_id).first()
    if exists:
        raise HTTPException(status_code=409, detail="岗位ID已存在")
    job = Job(**req.model_dump(), status="valid")
    db.add(job)
    db.commit()
    db.refresh(job)
    return _job_dict(job)


@router.put("/jobs/{job_id}")
def update_job(job_id: str, req: JobUpdate, db: Session = Depends(get_db)):

    job = db.query(Job).filter_by(job_id=job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    # exclude_unset:只更新请求里实际传了的字段;主键不允许改
    data = req.model_dump(exclude_unset=True)
    data.pop("job_id", None)
    for k, v in data.items():
        setattr(job, k, v)
    db.commit()
    db.refresh(job)
    return _job_dict(job)

@router.get("/jobs/{job_id}")
def get_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter_by(job_id=job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    tags = db.query(JobTag).filter_by(job_id=job_id).all()
    detail = _job_dict(job)
    detail["tags"] = [
        {"tag_id": t.tag_id, "tag_value": t.tag_value} for t in tags
    ]
    return detail


@router.get("/jobs")
def list_jobs(
    city: str | None = None,
    direction: str | None = None,
    tag_id: str | None = None,
    tag_value: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Job).filter(Job.status == "valid")
    if city:
        query = query.filter(Job.city == city)
    if direction:
        query = query.filter(Job.direction == direction)
    # 标签筛选:关联 job_tag 长表过滤
    if tag_id:
        query = query.join(JobTag, JobTag.job_id == Job.job_id).filter(
            JobTag.tag_id == tag_id
        )
        if tag_value:
            query = query.filter(JobTag.tag_value == tag_value)
    jobs = query.all()
    return {"total": len(jobs), "jobs": [_job_dict(j) for j in jobs]}
