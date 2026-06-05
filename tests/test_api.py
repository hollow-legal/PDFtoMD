import io
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.storage import _jobs


@pytest.fixture(autouse=True)
def clear_jobs():
    _jobs.clear()
    yield
    _jobs.clear()


@pytest.fixture
def client():
    return TestClient(app)


def _make_pdf_bytes() -> bytes:
    from reportlab.pdfgen import canvas as rl_canvas
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf)
    c.drawString(100, 750, "Test PDF content for API tests")
    c.save()
    return buf.getvalue()


class TestHealth:
    def test_health_ok(self, client):
        res = client.get("/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ok"
        assert "vlm_available" in data


class TestConvert:
    def test_reject_non_pdf(self, client):
        res = client.post(
            "/api/convert",
            files={"file": ("test.txt", b"hello", "text/plain")},
        )
        assert res.status_code == 400

    def test_upload_pdf_returns_job_id(self, client):
        pdf_bytes = _make_pdf_bytes()

        mock_result = MagicMock()
        mock_result.markdown = "# Test\n\nContent"
        mock_result.output_path = MagicMock()
        mock_result.output_path.exists.return_value = True
        mock_result.pages_processed = 1
        mock_result.pages_via_vlm = 0

        with patch("src.api.routes.convert._converter") as mock_conv:
            mock_conv.convert.return_value = mock_result

            res = client.post(
                "/api/convert",
                files={"file": ("test.pdf", pdf_bytes, "application/pdf")},
            )

        assert res.status_code == 200
        data = res.json()
        assert "job_id" in data
        assert data["status"] in ("pending", "processing", "done")

    def test_status_unknown_job(self, client):
        res = client.get("/api/status/nonexistent-job-id")
        assert res.status_code == 404

    def test_result_unknown_job(self, client):
        res = client.get("/api/result/nonexistent-job-id")
        assert res.status_code == 404


class TestJobLifecycle:
    def test_full_cycle(self, client):
        from pathlib import Path
        import tempfile

        pdf_bytes = _make_pdf_bytes()
        tmp = Path(tempfile.mkdtemp())
        result_file = tmp / "result.md"
        result_file.write_text("# Resultado\n\nConteúdo convertido.", encoding="utf-8")

        mock_result = MagicMock()
        mock_result.markdown = "# Resultado\n\nConteúdo convertido."
        mock_result.output_path = result_file
        mock_result.pages_processed = 1
        mock_result.pages_via_vlm = 0

        with patch("src.api.routes.convert._converter") as mock_conv:
            mock_conv.convert.return_value = mock_result

            upload_res = client.post(
                "/api/convert",
                files={"file": ("doc.pdf", pdf_bytes, "application/pdf")},
            )
            job_id = upload_res.json()["job_id"]

        # Mark job as done manually for testing
        from src.storage import update_job
        update_job(job_id, status="done", result_path=result_file)

        status_res = client.get(f"/api/status/{job_id}")
        assert status_res.json()["status"] == "done"

        result_res = client.get(f"/api/result/{job_id}")
        assert result_res.status_code == 200
        assert "Resultado" in result_res.text
