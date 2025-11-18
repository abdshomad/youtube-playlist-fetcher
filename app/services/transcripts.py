"""Helpers for downloading, converting, and packaging YouTube transcripts."""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional
from zipfile import ZIP_DEFLATED, ZipFile

import yt_dlp
from yt_dlp.utils import DownloadError

from scripts.vtt_to_txt import convert_vtt_to_txt

logger = logging.getLogger(__name__)


class TranscriptError(RuntimeError):
    """Domain-specific exception for transcript related failures."""


@dataclass
class VideoInfo:
    video_id: str
    title: str
    url: str


@dataclass
class TranscriptJob:
    job_id: str
    playlist_url: str
    video: VideoInfo
    vtt_filename: str
    txt_filename: str
    zip_filename: str
    created_at: str

    def attach_workspace(self, data_root: Path) -> "TranscriptJobWithPaths":
        workspace = data_root / self.job_id
        return TranscriptJobWithPaths(
            job_id=self.job_id,
            playlist_url=self.playlist_url,
            video=self.video,
            vtt_path=workspace / self.vtt_filename,
            txt_path=workspace / self.txt_filename,
            zip_path=workspace / self.zip_filename,
            created_at=self.created_at,
        )


@dataclass
class TranscriptJobWithPaths:
    job_id: str
    playlist_url: str
    video: VideoInfo
    vtt_path: Path
    txt_path: Path
    zip_path: Path
    created_at: str


JOB_METADATA_FILENAME = "job.json"


def process_playlist(playlist_url: str, data_root: Path) -> TranscriptJobWithPaths:
    """End-to-end workflow for producing transcript artifacts from a playlist."""
    normalized_url = playlist_url.strip()
    if not normalized_url:
        raise TranscriptError("Playlist URL cannot be empty.")

    video = _resolve_first_video(normalized_url)
    job_id = uuid.uuid4().hex
    workspace = data_root / job_id
    workspace.mkdir(parents=True, exist_ok=True)

    vtt_filename = _download_vtt(video, workspace)
    txt_filename, zip_filename = build_txt_bundle(
        workspace / vtt_filename, workspace, video.video_id
    )

    job = TranscriptJob(
        job_id=job_id,
        playlist_url=normalized_url,
        video=video,
        vtt_filename=vtt_filename,
        txt_filename=txt_filename,
        zip_filename=zip_filename,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    _persist_job(job, workspace)
    return job.attach_workspace(data_root)


def build_txt_bundle(vtt_path: Path, workspace: Path, video_id: str) -> tuple[str, str]:
    """Convert a VTT file into plain text and zip it for download."""
    if not vtt_path.exists():
        raise TranscriptError(f"Transcript file not found: {vtt_path}")

    txt_name = f"{video_id}.txt"
    txt_path = workspace / txt_name
    convert_vtt_to_txt(vtt_path, txt_path)

    zip_name = f"{video_id}.zip"
    zip_path = workspace / zip_name
    with ZipFile(zip_path, "w", ZIP_DEFLATED) as zip_file:
        zip_file.write(txt_path, arcname=txt_name)

    return txt_name, zip_name


def load_job(job_id: str, data_root: Path) -> TranscriptJobWithPaths:
    """Fetch persisted job metadata and map to file paths."""
    workspace = data_root / job_id
    metadata_path = workspace / JOB_METADATA_FILENAME
    if not metadata_path.exists():
        raise TranscriptError(f"No transcript artifacts found for job: {job_id}")

    payload = json.loads(metadata_path.read_text(encoding="utf-8"))
    video = VideoInfo(**payload["video"])
    job = TranscriptJob(
        job_id=payload["job_id"],
        playlist_url=payload["playlist_url"],
        video=video,
        vtt_filename=payload["vtt_filename"],
        txt_filename=payload["txt_filename"],
        zip_filename=payload["zip_filename"],
        created_at=payload["created_at"],
    )
    return job.attach_workspace(data_root)


def _persist_job(job: TranscriptJob, workspace: Path) -> None:
    metadata_path = workspace / JOB_METADATA_FILENAME
    payload = {
        **asdict(job),
        "video": asdict(job.video),
    }
    metadata_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _resolve_first_video(playlist_url: str) -> VideoInfo:
    ydl_opts = {
        "extract_flat": True,
        "skip_download": True,
        "quiet": True,
        "no_warnings": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(playlist_url, download=False)
    except DownloadError as exc:
        raise TranscriptError(f"Failed to inspect playlist: {exc}") from exc

    entries = info.get("entries") or []
    entry = _first_entry(entries)
    if entry:
        video_id = entry.get("id")
        if not video_id:
            raise TranscriptError("Playlist entry is missing a video id.")
        title = entry.get("title") or "Untitled video"
        return VideoInfo(
            video_id=video_id,
            title=title,
            url=f"https://www.youtube.com/watch?v={video_id}",
        )

    video_id = info.get("id")
    if not video_id:
        raise TranscriptError("Could not resolve a video from the provided URL.")
    title = info.get("title") or "Untitled video"
    return VideoInfo(
        video_id=video_id,
        title=title,
        url=info.get("webpage_url") or playlist_url,
    )


def _first_entry(entries: Iterable[dict]) -> Optional[dict]:
    for entry in entries:
        if not entry:
            continue
        if "entries" in entry:
            nested = _first_entry(entry.get("entries") or [])
            if nested:
                return nested
            continue
        return entry
    return None


def _download_vtt(video: VideoInfo, workspace: Path) -> str:
    ydl_opts = {
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitlesformat": "vtt",
        "subtitleslangs": ["en", "en-US", "en.*"],
        "quiet": True,
        "no_warnings": True,
        "outtmpl": str(workspace / "%(id)s"),
        "overwrites": True,
        "noplaylist": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([video.url])
    except DownloadError as exc:
        raise TranscriptError(f"Unable to download subtitles: {exc}") from exc

    vtt_path = _pick_vtt_file(workspace, video.video_id)
    logger.info("Downloaded transcript for %s -> %s", video.video_id, vtt_path.name)
    return vtt_path.name


def _pick_vtt_file(workspace: Path, video_id: str) -> Path:
    matches = sorted(workspace.glob(f"{video_id}*.vtt"))
    if not matches:
        raise TranscriptError(
            "YouTube did not provide a transcript for this video. "
            "Try a different language or video."
        )
    return matches[0]


__all__ = [
    "TranscriptError",
    "VideoInfo",
    "TranscriptJob",
    "TranscriptJobWithPaths",
    "process_playlist",
    "load_job",
    "build_txt_bundle",
]

