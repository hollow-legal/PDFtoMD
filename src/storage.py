import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

_jobs: dict[str, "Job"] = {}


@dataclass
class Job:
    job_id: str
    status: str  # pending | processing | done | error
    pdf_path: Path
    progress_pct: float = 0.0
    current_page: int = 0
    total_pages: int = 0
    pages_via_vlm: int = 0
    result_path: Path | None = None
    error: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


def create_job(pdf_path: Path) -> Job:
    job_id = str(uuid.uuid4())
    job = Job(job_id=job_id, status="pending", pdf_path=pdf_path)
    _jobs[job_id] = job
    return job


def get_job(job_id: str) -> Job | None:
    return _jobs.get(job_id)


def update_job(job_id: str, **kwargs) -> Job | None:
    job = _jobs.get(job_id)
    if job is None:
        return None
    for key, value in kwargs.items():
        setattr(job, key, value)
    return job


def cleanup_expired(ttl_seconds: int) -> None:
    now = datetime.now(timezone.utc)
    expired = [
        jid
        for jid, job in _jobs.items()
        if (now - job.created_at).total_seconds() > ttl_seconds
    ]
    for jid in expired:
        job = _jobs.pop(jid)
        if job.pdf_path and job.pdf_path.exists():
            job.pdf_path.unlink(missing_ok=True)
        if job.result_path and job.result_path.exists():
            job.result_path.unlink(missing_ok=True)
