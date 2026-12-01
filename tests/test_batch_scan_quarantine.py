import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("batch_scan", ROOT / "scripts" / "batch_scan.py")
assert SPEC and SPEC.loader
batch_scan = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(batch_scan)


def _write(path: Path, content: bytes = b"GGUF-test") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def test_quarantine_is_collision_safe_and_writes_manifest(tmp_path):
    models = tmp_path / "models"
    first = _write(models / "a" / "same.gguf", b"first")
    second = _write(models / "b" / "same.gguf", b"second")
    results = [
        {"file": str(first), "verdict": "MALICIOUS", "detail": "first"},
        {"file": str(second), "verdict": "MALICIOUS", "detail": "second"},
    ]
    quarantine = tmp_path / "quarantine"

    info = batch_scan.quarantine_results(results, quarantine)

    assert info["moved"] == 2
    assert info["skipped"] == 0
    assert not first.exists()
    assert not second.exists()
    assert len(list(quarantine.glob("*.gguf"))) == 2
    manifest = json.loads((quarantine / "quarantine-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["entries"]) == 2
    assert all(len(entry["sha256"]) == 64 for entry in manifest["entries"])
    assert all(Path(entry["quarantined_path"]).is_file() for entry in manifest["entries"])
    assert {entry["verdict"] for entry in manifest["entries"]} == {"MALICIOUS"}


def test_dry_run_reports_targets_without_moving_or_writing_manifest(tmp_path):
    model = _write(tmp_path / "models" / "flagged.gguf")
    results = [{"file": str(model), "verdict": "MALICIOUS", "detail": "flagged"}]
    quarantine = tmp_path / "quarantine"

    info = batch_scan.quarantine_results(results, quarantine, dry_run=True)

    assert info["moved"] == 1
    assert info["manifest"] is None
    assert model.exists()
    assert not quarantine.exists()
    assert results[0]["quarantine_dry_run"] is True
    assert results[0]["quarantine_target"].endswith("flagged.gguf")


def test_verdict_selection_moves_only_requested_verdicts(tmp_path):
    clean = _write(tmp_path / "models" / "clean.gguf")
    suspicious = _write(tmp_path / "models" / "suspicious.gguf")
    malicious = _write(tmp_path / "models" / "malicious.gguf")
    results = [
        {"file": str(clean), "verdict": "CLEAN"},
        {"file": str(suspicious), "verdict": "SUSPICIOUS"},
        {"file": str(malicious), "verdict": "MALICIOUS"},
    ]
    quarantine = tmp_path / "quarantine"

    info = batch_scan.quarantine_results(results, quarantine, verdicts={"MALICIOUS"})

    assert info["moved"] == 1
    assert clean.exists()
    assert suspicious.exists()
    assert not malicious.exists()
    manifest = json.loads((quarantine / "quarantine-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["entries"]) == 1
    assert manifest["entries"][0]["verdict"] == "MALICIOUS"


def test_manifest_accumulates_across_runs(tmp_path):
    first = _write(tmp_path / "models" / "first.gguf", b"first")
    second = _write(tmp_path / "models" / "second.gguf", b"second")
    quarantine = tmp_path / "quarantine"

    batch_scan.quarantine_results(
        [{"file": str(first), "verdict": "MALICIOUS"}],
        quarantine,
    )
    batch_scan.quarantine_results(
        [{"file": str(second), "verdict": "SUSPICIOUS"}],
        quarantine,
    )

    manifest = json.loads((quarantine / "quarantine-manifest.json").read_text(encoding="utf-8"))
    assert [entry["verdict"] for entry in manifest["entries"]] == ["MALICIOUS", "SUSPICIOUS"]


def test_html_report_escapes_dynamic_values_and_shows_quarantine(tmp_path):
    result = {
        "file": str(tmp_path / "<script>.gguf"),
        "verdict": "MALICIOUS",
        "detail": "<img src=x onerror=alert(1)>",
        "sha256": "a" * 64,
        "quarantined_path": str(tmp_path / "quarantine" / "moved.gguf"),
    }
    quarantine_info = {
        "moved": 1,
        "skipped": 0,
        "manifest": str(tmp_path / "quarantine" / "quarantine-manifest.json"),
        "entries": [
            {
                "original_path": str(tmp_path / "<script>.gguf"),
                "quarantined_path": str(tmp_path / "quarantine" / "moved.gguf"),
                "sha256": "a" * 64,
                "verdict": "MALICIOUS",
                "quarantined_at": "2026-12-01T00:00:00Z",
            }
        ],
    }

    page = batch_scan.render_html([result], directory=tmp_path, quarantine_info=quarantine_info)

    assert "<script>" not in page
    assert "&lt;script&gt;" in page
    assert "&lt;img src=x onerror=alert(1)&gt;" in page
    assert "MALICIOUS" in page
    assert "Quarantine" in page
    assert "a" * 64 in page
    assert "quarantine-manifest.json" in page
