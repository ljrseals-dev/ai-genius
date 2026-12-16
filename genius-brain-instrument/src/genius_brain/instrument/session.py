"""Session export and validation for the CMOS handoff (integration/session-contract.md, v1.0).

Writes role-labelled MIDI and WAV stems plus ``session.json`` (SHA-256 of every referenced
file, generator config, seed, ledger summary). ``validate_session`` is the consumer-side
check the contract requires: every path confined, every hash verified, nothing skipped.
Descriptive interchange only: CMOS v1.0.0 does not read this file."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from .enigma import CHANNEL, PROGRAM, Song
from .fx import normalize
from .midi import to_smf_multitrack
from .mixer import motif_mix
from .safeio import UnsafePath, atomic_write_bytes, atomic_write_text, safe_join, sha256_file
from .synth import wav_bytes, wav_bytes_stereo

SCHEMA_VERSION = "1.0"
PRODUCER_NAME = "Genius Brain Instrument"
PRODUCER_VERSION = "0.1.0"
MANIFEST_NAME = "session.json"

# Contract roles; the mixer's own role map uses the same pad/bass/pulse/lead/rap grouping.
TRACK_ROLE = {"pad": "keys", "bass": "bass", "pulse": "guitar", "lead": "lead", "rap": "vocal"}
TRACK_DISPLAY = {"pad": "Pad", "bass": "Bass", "pulse": "Pulse", "lead": "Lead", "rap": "Rap"}
# Names must match the CMOS v1.0.0 preset table in CMOS-VST3/README.md.
CMOS_PRESET = {"keys": "Clean Console", "bass": "Warm Tape", "guitar": "Clean Console",
               "lead": "Clean Console", "vocal": "Clean Console", "mix_bus": "Punchy Bus"}
CMOS_PRESETS = frozenset({"Clean Console", "Punchy Bus", "Warm Tape", "Broadcast", "STANK FUNK"})

_SHA = re.compile(r"^[0-9a-f]{64}$")
_ISO_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def session_id(song: Song, sr: int) -> str:
    """Stable id derived from the generator config, so the same inputs give the same id."""
    s = song.spec
    cfg = json.dumps({"k": s.key, "m": s.mode, "t": s.tempo, "seed": s.seed, "v": s.vocal,
                      "sr": sr, "sec": [(x.name, x.bars, x.density) for x in s.sections]},
                     sort_keys=True)
    return f"enigma-{s.seed}-{hashlib.sha256(cfg.encode()).hexdigest()[:10]}"


def export_session(song: Song, out: Path, sr: int = 44100, target_lufs: float = -16.0,
                   created_utc: str | None = None) -> dict[str, object]:
    """Write midi/, audio/ and session.json under ``out``; return the manifest."""
    if sr <= 0:
        raise ValueError("sample rate must be positive")
    out.mkdir(parents=True, exist_ok=True)
    stems = song.render_stems(sr)
    tracks: list[dict[str, object]] = []
    for i, name in enumerate(n for n in song.tracks if song.tracks[n]):
        role = TRACK_ROLE[name]
        mid = f"midi/{name}.mid"
        wav = f"audio/{name}.wav"
        atomic_write_bytes(safe_join(out, mid), to_smf_multitrack(
            [(name, CHANNEL[name], PROGRAM[name], song.tracks[name])], song.spec.tempo))
        atomic_write_bytes(safe_join(out, wav), wav_bytes(normalize(stems[name]), sr))
        tracks.append({
            "track_id": f"track-{i + 1:03d}", "name": TRACK_DISPLAY[name], "role": role,
            "midi_file": mid, "audio_file": wav,
            "sha256": {mid: sha256_file(safe_join(out, mid)),
                       wav: sha256_file(safe_join(out, wav))},
            "gain_db": 0.0, "pan": 0.0, "suggested_cmos_preset": CMOS_PRESET[role],
        })
    left, right, rep = motif_mix(stems, sr, target_lufs=target_lufs)
    mix = "audio/mix.wav"
    atomic_write_bytes(safe_join(out, mix), wav_bytes_stereo(left, right, sr))
    tracks.append({
        "track_id": f"track-{len(tracks) + 1:03d}", "name": "Mix", "role": "mix_bus",
        "audio_file": mix, "sha256": {mix: sha256_file(safe_join(out, mix))},
        "gain_db": 0.0, "pan": 0.0, "suggested_cmos_preset": CMOS_PRESET["mix_bus"],
    })
    s = song.spec
    manifest: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "session_id": session_id(song, sr),
        "created_utc": created_utc or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "producer": {"name": PRODUCER_NAME, "version": PRODUCER_VERSION},
        "tempo_bpm": float(s.tempo),
        "meter": {"numerator": 4, "denominator": 4},
        "sample_rate_hz": sr,
        "tracks": tracks,
        "provenance": {
            "gear": [str(x["gear"]) for x in song.sections],
            "ledger_verified": song.ledger.verify(),
            "ledger_entries": len(song.ledger.entries),
            "ledger_head": (song.ledger.entries[-1].get("hash") if song.ledger.entries else None),
            "seed": s.seed,
            "config": {"key": s.key, "mode": s.mode, "tempo": s.tempo, "vocal": s.vocal,
                       "target_lufs": target_lufs, "mixer": "motif"},
            "mix_report": rep,
            "notes": "Descriptive interchange data; CMOS v1.0.0 does not parse this file.",
        },
    }
    atomic_write_text(safe_join(out, MANIFEST_NAME), json.dumps(manifest, indent=2))
    return manifest


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate_session(session_dir: Path) -> list[str]:
    """Return problems (empty = valid). Any missing or mismatched file is a hard error."""
    try:
        man = json.loads(safe_join(session_dir, MANIFEST_NAME).read_text())
    except (OSError, ValueError, UnsafePath) as exc:
        return [f"{MANIFEST_NAME} unreadable: {exc}"]
    if not isinstance(man, dict):
        return [f"{MANIFEST_NAME} is not an object"]
    p: list[str] = []
    if man.get("schema_version") != SCHEMA_VERSION:
        p.append(f"unsupported schema_version {man.get('schema_version')!r}")
    if not isinstance(man.get("session_id"), str) or not man.get("session_id"):
        p.append("session_id must be a non-empty string")
    cu = man.get("created_utc")
    if not (isinstance(cu, str) and _ISO_UTC.match(cu)):
        p.append("created_utc must be ISO-8601 UTC (YYYY-MM-DDTHH:MM:SSZ)")
    prod = man.get("producer")
    if not (isinstance(prod, dict) and prod.get("name") and prod.get("version")):
        p.append("producer needs name and version")
    t = man.get("tempo_bpm")
    if not (_num(t) and t > 0):  # type: ignore[operator]
        p.append("tempo_bpm must be a positive number")
    meter = man.get("meter")
    if not (isinstance(meter, dict) and all(isinstance(meter.get(k), int) and meter[k] > 0
                                            for k in ("numerator", "denominator"))):
        p.append("meter needs positive integer numerator and denominator")
    sr = man.get("sample_rate_hz")
    if not (isinstance(sr, int) and not isinstance(sr, bool) and sr > 0):
        p.append("sample_rate_hz must be a positive integer")
    if not isinstance(man.get("provenance"), dict):
        p.append("provenance must be an object")
    tracks = man.get("tracks")
    if not isinstance(tracks, list) or not tracks:
        return p + ["tracks must be a non-empty array"]
    seen: set[str] = set()
    for i, tr in enumerate(tracks):
        tag = f"tracks[{i}]"
        if not isinstance(tr, dict):
            p.append(f"{tag} is not an object")
            continue
        for k in ("track_id", "name", "role"):
            if not isinstance(tr.get(k), str) or not tr.get(k):
                p.append(f"{tag}.{k} must be a non-empty string")
        tid = tr.get("track_id")
        if isinstance(tid, str):
            if tid in seen:
                p.append(f"{tag}: duplicate track_id {tid!r}")
            seen.add(tid)
        files = [tr[k] for k in ("midi_file", "audio_file") if k in tr]
        if not files:
            p.append(f"{tag} needs midi_file and/or audio_file")
        hashes = tr.get("sha256")
        if not isinstance(hashes, dict):
            p.append(f"{tag}.sha256 must be an object")
            hashes = {}
        for k in ("gain_db", "pan"):
            if k in tr and not _num(tr[k]):
                p.append(f"{tag}.{k} must be a number")
        if "pan" in tr and _num(tr["pan"]) and not -1.0 <= tr["pan"] <= 1.0:
            p.append(f"{tag}.pan must be within [-1, 1]")
        if "suggested_cmos_preset" in tr and tr["suggested_cmos_preset"] not in CMOS_PRESETS:
            p.append(f"{tag}.suggested_cmos_preset {tr['suggested_cmos_preset']!r} is not a "
                     "CMOS v1.0.0 preset")
        for name in files:
            if not isinstance(name, str):
                p.append(f"{tag}: file name must be a string")
                continue
            want = hashes.get(name)
            if not (isinstance(want, str) and _SHA.match(want)):
                p.append(f"{tag}: missing or malformed sha256 for {name}")
                continue
            try:
                fp = safe_join(session_dir, name)
            except UnsafePath as exc:
                p.append(f"{tag}: unsafe path {name!r}: {exc}")
                continue
            if not fp.is_file():
                p.append(f"{tag}: missing file {name}")
            elif sha256_file(fp) != want:
                p.append(f"{tag}: hash mismatch {name}")
        extra = set(hashes) - set(files)
        if extra:
            p.append(f"{tag}: sha256 lists unreferenced files {sorted(extra)}")
    return p
