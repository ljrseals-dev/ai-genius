import json
import os
from pathlib import Path

import pytest

from genius_brain.instrument import EnigmaSpec, SectionSpec, compose
from genius_brain.instrument.session import (
    CMOS_PRESETS,
    MANIFEST_NAME,
    export_session,
    validate_session,
)

TINY = (SectionSpec("intro", 1, 0.25), SectionSpec("verse", 2, 0.6), SectionSpec("outro", 1, 0.2))
STAMP = "2026-12-16T00:00:00Z"


@pytest.fixture(scope="module")
def sess(tmp_path_factory):
    out = tmp_path_factory.mktemp("sess")
    man = export_session(compose(EnigmaSpec(sections=TINY, seed=3)), out, sr=8000,
                         created_utc=STAMP)
    return out, man


def fresh(tmp_path, seed=3):
    return export_session(compose(EnigmaSpec(sections=TINY, seed=seed)), tmp_path, sr=8000,
                          created_utc=STAMP)


def edit(out: Path, fn):
    p = out / MANIFEST_NAME
    m = json.loads(p.read_text())
    fn(m)
    p.write_text(json.dumps(m))


def test_export_validates_and_has_contract_fields(sess):
    out, man = sess
    assert validate_session(out) == []
    for k in ("schema_version", "session_id", "created_utc", "producer", "tempo_bpm", "meter",
              "sample_rate_hz", "tracks", "provenance"):
        assert k in man
    roles = [t["role"] for t in man["tracks"]]
    assert roles[-1] == "mix_bus" and "bass" in roles and "keys" in roles
    assert man["provenance"]["ledger_verified"] is True
    assert man["provenance"]["seed"] == 3
    assert all(t["suggested_cmos_preset"] in CMOS_PRESETS for t in man["tracks"])
    for t in man["tracks"]:
        for f in t["sha256"]:
            assert (out / f).is_file()
    assert (out / "midi" / "pad.mid").read_bytes()[:4] == b"MThd"


def test_deterministic_for_same_inputs(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    ma, mb = fresh(a), fresh(b)
    assert ma["session_id"] == mb["session_id"]
    assert [t["sha256"] for t in ma["tracks"]] == [t["sha256"] for t in mb["tracks"]]
    assert fresh(tmp_path / "c", seed=4)["session_id"] != ma["session_id"]


def test_hash_mismatch_and_missing_file_are_hard_errors(tmp_path):
    fresh(tmp_path)
    (tmp_path / "audio" / "bass.wav").write_bytes(b"tampered")
    assert any("hash mismatch audio/bass.wav" in x for x in validate_session(tmp_path))
    (tmp_path / "midi" / "pad.mid").unlink()
    assert any("missing file midi/pad.mid" in x for x in validate_session(tmp_path))


@pytest.mark.parametrize("bad", ["../evil.wav", "/etc/passwd", "audio/\x00x.wav"])
def test_unsafe_paths_rejected(tmp_path, bad):
    fresh(tmp_path)

    def f(m):
        t = m["tracks"][0]
        t["audio_file"] = bad
        t["sha256"] = {bad: "0" * 64, t["midi_file"]: t["sha256"][t["midi_file"]]}
    edit(tmp_path, f)
    assert any("unsafe path" in x for x in validate_session(tmp_path))


def test_symlink_escape_rejected(tmp_path):
    fresh(tmp_path)
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    (outside / "x.wav").write_bytes(b"x")
    os.symlink(outside, tmp_path / "link")

    def f(m):
        t = m["tracks"][0]
        t["audio_file"] = "link/x.wav"
        t["sha256"]["link/x.wav"] = "0" * 64
    edit(tmp_path, f)
    assert any("symlink" in x for x in validate_session(tmp_path))


@pytest.mark.parametrize("mutate,needle", [
    (lambda m: m.update(schema_version="2.0"), "schema_version"),
    (lambda m: m.update(tempo_bpm=0), "tempo_bpm"),
    (lambda m: m.update(sample_rate_hz=0), "sample_rate_hz"),
    (lambda m: m.update(created_utc="yesterday"), "created_utc"),
    (lambda m: m.update(tracks=[]), "tracks"),
    (lambda m: m["tracks"][0].update(pan=2), "pan"),
    (lambda m: m["tracks"][0].update(suggested_cmos_preset="Nope"), "preset"),
    (lambda m: m["tracks"][0].pop("midi_file") and m["tracks"][0].pop("audio_file"), "needs"),
    (lambda m: m["tracks"][1].update(track_id=m["tracks"][0]["track_id"]), "duplicate"),
    (lambda m: m["tracks"][0]["sha256"].update({"audio/pad.wav": "zz"}), "malformed"),
])
def test_schema_violations(tmp_path, mutate, needle):
    fresh(tmp_path)
    edit(tmp_path, mutate)
    assert any(needle in x for x in validate_session(tmp_path))


def test_unreadable_manifest(tmp_path):
    assert any("unreadable" in x for x in validate_session(tmp_path))
    (tmp_path / MANIFEST_NAME).write_text("[1]")
    assert validate_session(tmp_path) == [f"{MANIFEST_NAME} is not an object"]


def test_example_manifest_placeholders_fail_validation(tmp_path):
    ex = Path(__file__).resolve().parents[2] / "integration" / "session-manifest.example.json"
    if ex.exists():  # the shipped example must never pass as real evidence
        (tmp_path / MANIFEST_NAME).write_text(ex.read_text())
        probs = validate_session(tmp_path)
        assert probs and any("sha256" in x for x in probs)
