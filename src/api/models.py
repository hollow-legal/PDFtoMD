from pydantic import BaseModel


class ConvertResponse(BaseModel):
    job_id: str
    status: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    progress_pct: float
    current_page: int
    total_pages: int
    pages_via_vlm: int
    error: str | None = None


class HealthResponse(BaseModel):
    status: str
    vlm_available: bool
