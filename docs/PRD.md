# Playlist Transcript App PRD

## Goal

Provide a lightweight FastAPI experience that receives a YouTube playlist URL,
previews the first video for verification, and delivers transcripts in VTT and
plain-text (zipped) formats suitable for downstream processing.

## Personas

- **Researcher** – needs quick access to cleaned transcripts for reference.
- **Engineer** – validates dataset quality before feeding models.

## Requirements

1. Accept a playlist URL via web form.
2. Resolve and preview the first video to confirm correct input.
3. Download the video transcript using `yt-dlp` (auto subtitles as fallback).
4. Convert the transcript to `.txt` using `scripts/vtt_to_txt.py`.
5. Package the text file into a `.zip`.
6. Offer direct download links for both `.vtt` and zipped `.txt`.
7. Expose a `/healthz` endpoint for uptime checks.
8. Persist lightweight metadata per request for future downloads.

## Success Metrics

- Transcript prepared under 30 seconds for average playlist.
- Zero blocking UI operations (handled via FastAPI worker threads).

