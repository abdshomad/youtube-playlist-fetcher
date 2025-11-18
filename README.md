# Playlist Transcript App

A FastAPI web application for downloading YouTube playlist transcripts. The UI takes a playlist URL, previews the first video, and provides direct download links to both the original VTT captions and a cleaned TXT version zipped for convenience.

## Features
- Accepts any public YouTube playlist URL.
- Resolves and previews the first video (via embed) so you can confirm the selection.
- Downloads subtitles using `yt-dlp`, including auto-generated tracks when necessary.
- Converts WebVTT captions to readable plaintext paragraphs through the shared `scripts/vtt_to_txt.py`.
- Packages TXT output into a ZIP archive for bulk processing.
- Persists each request under a unique job id to enable re-downloads.

## Requirements
- Python 3.12+
- FFmpeg (needed by `yt-dlp` when extracting subtitles)
- Node/Pnpm are **not** required; this is a backend-only app.

Install dependencies (inside the repo):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Running the Server

```bash
source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Then open http://127.0.0.1:8000/ to access the UI.

### Health Check
`GET /healthz` returns `{"status": "ok"}` for quick monitoring.

## Project Layout

```
app/
  main.py             # FastAPI entrypoint, template rendering, handlers
  services/
    transcripts.py    # Core playlist/subtitle workflow
transcripts/          # Sample transcripts for local testing
scripts/
  vtt_to_txt.py       # Utility referenced both by CLI scripts and FastAPI service
tests/
  test_transcripts.py # Pytest coverage for subtitle conversion bundle
  reports-*.md        # Manual test logs (timestamped)
```

## Testing

```bash
source .venv/bin/activate
pytest
```

See `tests/reports-YYYYMMDD-NN.md` for manual verification runs, including screenshots under `./screenshots/`.

## Troubleshooting

- **Missing subtitles**: some videos simply do not expose captions; `transcripts._pick_vtt_file` surfaces a helpful error. Try another video or language track.
- **Permission errors when downloading**: ensure FFmpeg and `yt-dlp` are on your `PATH`. Upgrading `yt-dlp` often fixes YouTube response changes.
- **Large playlists**: currently only the *first* entry is processed to keep UX quick. Extend `process_playlist` if you need multi-video support.

Feel free to open issues/PRs with enhancements or bug reports.

