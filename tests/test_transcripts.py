from pathlib import Path
from zipfile import ZipFile

import pytest

from app.services import transcripts


@pytest.fixture()
def sample_vtt_path() -> Path:
    root = Path(__file__).resolve().parents[1]
    path = root / "transcripts" / "sample-one-file" / "transcript.en.vtt"
    if not path.exists():
        raise RuntimeError("Expected sample transcript file is missing.")
    return path


def test_build_txt_bundle(tmp_path: Path, sample_vtt_path: Path) -> None:
    workspace = tmp_path / "job"
    workspace.mkdir()

    job_vtt = workspace / "abc123.en.vtt"
    job_vtt.write_text(sample_vtt_path.read_text(encoding="utf-8"), encoding="utf-8")

    txt_name, zip_name = transcripts.build_txt_bundle(job_vtt, workspace, "abc123")

    txt_path = workspace / txt_name
    assert txt_path.exists(), "TXT export should be created"
    contents = txt_path.read_text(encoding="utf-8").strip()
    assert contents, "TXT export should contain transcript text"

    zip_path = workspace / zip_name
    assert zip_path.exists(), "ZIP archive should be created"
    with ZipFile(zip_path, "r") as archive:
        names = archive.namelist()
        assert "abc123.txt" in names
        extracted = archive.read("abc123.txt").decode("utf-8").strip()
        assert extracted.startswith(contents.splitlines()[0])

