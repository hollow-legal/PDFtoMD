from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from src.api.routes.convert import router as convert_router
from src.api.routes.health import router as health_router

app = FastAPI(title="PDFtoMD", version="0.1.0", docs_url="/docs")

app.include_router(health_router)
app.include_router(convert_router)

_frontend = Path(__file__).parent.parent.parent / "frontend"
if _frontend.exists():
    app.mount("/", StaticFiles(directory=str(_frontend), html=True), name="frontend")
