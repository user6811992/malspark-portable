import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "model_baseline", ROOT / "scripts" / "model_baseline.py"
)
assert SPEC and SPEC.loader
baseline = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(baseline)


DIGEST = "a" * 64
OTHER = "b" * 64
PATH = Path("/models/model.gguf")


def test_cached_clean_requires_same_hash_and_clean_verdict():
    data = baseline.empty_baseline()
    assert not baseline.cached_clean(data, PATH, DIGEST)

    data["files"][str(PATH.resolve())] = {"verdict": "CLEAN", "sha256": DIGEST}
    assert baseline.cached_clean(data, PATH, DIGEST)
    assert not baseline.cached_clean(data, PATH, OTHER)

    data["files"][str(PATH.resolve())] = {"verdict": "SUSPICIOUS", "sha256": DIGEST}
    assert not baseline.cached_clean(data, PATH, DIGEST)


def test_allowlist_downgrades_only_matching_hash_and_rule():
    data = baseline.empty_baseline()
    data["allowlist"][DIGEST] = {"rule": "conditional_logic_bomb", "reason": "template"}

    verdict, notes = baseline.apply(
        data, PATH, DIGEST, "SUSPICIOUS", "conditional_logic_bomb: audio_out"
    )
    assert verdict == baseline.KNOWN_FP
    assert len(notes) == 1

    verdict, _ = baseline.apply(
        data, PATH, OTHER, "SUSPICIOUS", "conditional_logic_bomb: audio_out"
    )
    assert verdict == "SUSPICIOUS"

    verdict, _ = baseline.apply(data, PATH, DIGEST, "SUSPICIOUS", "unrelated rule")
    assert verdict == "SUSPICIOUS"

    verdict, _ = baseline.apply(data, PATH, DIGEST, "CLEAN", "conditional_logic_bomb")
    assert verdict == "CLEAN"


def test_changed_hash_is_flagged_but_real_findings_stay_findings():
    data = baseline.empty_baseline()
    data["files"][str(PATH.resolve())] = {"verdict": "CLEAN", "sha256": DIGEST}

    verdict, notes = baseline.apply(data, PATH, OTHER, "CLEAN", "clean")
    assert verdict == "CHANGED"
    assert notes

    verdict, _ = baseline.apply(data, PATH, OTHER, "MALICIOUS", "trojan detected")
    assert verdict == "MALICIOUS"


def test_apply_can_record_the_new_verdict():
    data = baseline.empty_baseline()
    baseline.apply(data, PATH, DIGEST, "CLEAN", "clean", update=True)
    entry = data["files"][str(PATH.resolve())]
    assert entry["sha256"] == DIGEST
    assert entry["verdict"] == "CLEAN"
    assert entry["scanned_at"].endswith("Z")


def test_corrupt_baseline_starts_empty(tmp_path):
    path = tmp_path / "baseline.json"
    path.write_text("{not json", encoding="utf-8")
    data = baseline.load(path)
    assert data == baseline.empty_baseline()
