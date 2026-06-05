import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse

from src.api.models import ConvertResponse, JobStatusResponse
from src.config import settings
from src.converters.pdf_converter import PDFConverter, ProgressUpdate
from src.storage import create_job, get_job, update_job

router = APIRouter(prefix="/api")
_converter = PDFConverter()


@router.post("/convert", response_model=ConvertResponse)
async def convert(
    background_tasks: BackgroundTasks,
    file: UploadFile,
    use_vlm_fallback: bool = Form(default=True),
) -> ConvertResponse:
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        # Also accept by extension for clients that send generic mime type
        if not (file.filename or "").lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    content = await file.read()
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum size of {settings.max_file_size_mb} MB",
        )

    tmp_dir = Path(tempfile.mkdtemp(prefix="pdftomd_"))
    pdf_path = tmp_dir / (file.filename or "upload.pdf")
    pdf_path.write_bytes(content)

    job = create_job(pdf_path)
    background_tasks.add_task(_run_conversion, job.job_id, pdf_path, tmp_dir, use_vlm_fallback)

    return ConvertResponse(job_id=job.job_id, status="pending")


@router.get("/status/{job_id}", response_model=JobStatusResponse)
def status(job_id: str) -> JobStatusResponse:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobStatusResponse(
        job_id=job.job_id,
        status=job.status,
        progress_pct=job.progress_pct,
        current_page=job.current_page,
        total_pages=job.total_pages,
        pages_via_vlm=job.pages_via_vlm,
        error=job.error,
    )


@router.get("/result/{job_id}")
def result(job_id: str) -> PlainTextResponse:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != "done":
        raise HTTPException(status_code=409, detail=f"Job is {job.status}")
    if job.result_path is None or not job.result_path.exists():
        raise HTTPException(status_code=500, detail="Result file missing")
    return PlainTextResponse(
        job.result_path.read_text(encoding="utf-8"),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{job_id}.md"'},
    )


def _run_conversion(
    job_id: str, pdf_path: Path, output_dir: Path, use_vlm_fallback: bool
) -> None:
    update_job(job_id, status="processing")

    def on_progress(p: ProgressUpdate) -> None:
        pct = (p.current_page / p.total_pages * 100) if p.total_pages else 0
        update_job(
            job_id,
            current_page=p.current_page,
            total_pages=p.total_pages,
            pages_via_vlm=p.pages_via_vlm,
            progress_pct=round(pct, 1),
        )

    try:
        conversion = _converter.convert(
            pdf_path,
            output_dir,
            use_vlm_fallback=use_vlm_fallback,
            progress_callback=on_progress,
        )
        update_job(
            job_id,
            status="done",
            progress_pct=100.0,
            result_path=conversion.output_path,
            total_pages=conversion.pages_processed,
            pages_via_vlm=conversion.pages_via_vlm,
        )
    except Exception as exc:
        update_job(job_id, status="error", error=str(exc))
