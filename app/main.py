"""FastAPI entrypoint for the playlist transcript web app."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.services import transcripts

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
TEMPLATES = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title="Playlist Transcript App", version="0.1.0")

app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static",
)


def _context_for_job(job: transcripts.TranscriptJobWithPaths) -> dict:
    return {
        "job": {
            "id": job.job_id,
            "video_title": job.video.title,
            "video_url": job.video.url,
            "video_id": job.video.video_id,
            "embed_url": f"https://www.youtube.com/embed/{job.video.video_id}",
            "vtt_download": f"/downloads/{job.job_id}/vtt",
            "zip_download": f"/downloads/{job.job_id}/txt-zip",
            "created_at": job.created_at,
        }
    }


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return TEMPLATES.TemplateResponse("index.html", {"request": request})


@app.post("/", response_class=HTMLResponse)
async def submit_playlist(request: Request, playlist_url: str = Form(...)) -> HTMLResponse:
    try:
        job = await run_in_threadpool(
            transcripts.process_playlist,
            playlist_url,
            DATA_DIR,
        )
    except transcripts.TranscriptError as exc:
        logger.warning("Playlist submission failed: %s", exc)
        context = {
            "request": request,
            "playlist_url": playlist_url,
            "error": str(exc),
        }
        return TEMPLATES.TemplateResponse(
            "index.html", context, status_code=status.HTTP_400_BAD_REQUEST
        )
    except Exception as exc:  # pragma: no cover
        logger.exception("Unexpected error while processing playlist.")
        context = {
            "request": request,
            "playlist_url": playlist_url,
            "error": "Unexpected error while processing playlist.",
        }
        return TEMPLATES.TemplateResponse(
            "index.html", context, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    context = {
        "request": request,
        "playlist_url": playlist_url,
        "success": "Transcript ready to download.",
        **_context_for_job(job),
    }
    return TEMPLATES.TemplateResponse("index.html", context)


@app.get("/downloads/{job_id}/vtt")
async def download_vtt(job_id: str) -> FileResponse:
    try:
        job = transcripts.load_job(job_id, DATA_DIR)
    except transcripts.TranscriptError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return FileResponse(
        job.vtt_path,
        media_type="text/vtt",
        filename=job.vtt_path.name,
    )


@app.get("/downloads/{job_id}/txt-zip")
async def download_txt_zip(job_id: str) -> FileResponse:
    try:
        job = transcripts.load_job(job_id, DATA_DIR)
    except transcripts.TranscriptError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return FileResponse(
        job.zip_path,
        media_type="application/zip",
        filename=job.zip_path.name,
    )


@app.get("/healthz")
async def healthcheck() -> dict:
    return {"status": "ok"}


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

