# Session interchange contract (v0.1)

## Purpose
A DAW-mediated handoff from Genius Brain to a host that loads CMOS. This contract is metadata for generated files; it is not a live plugin API.

## Required fields
- `schema_version`: string, currently `1.0`.
- `session_id`: stable unique session identifier.
- `created_utc`: ISO-8601 UTC timestamp.
- `producer`: application and version.
- `tempo_bpm`: positive number.
- `meter`: numerator and denominator.
- `sample_rate_hz`: positive integer.
- `tracks`: ordered array of tracks.
- `provenance`: Genius Brain gear/ledger summary where available.

Each track includes:
- `track_id`, `name`, `role` (e.g. drums, bass, keys, lead, vocal, mix_bus).
- `midi_file` and/or `audio_file`, relative to the session directory.
- `sha256` for each referenced file.
- optional `gain_db`, `pan`, and `suggested_cmos_preset`.

## Safety and determinism
- Resolve every file beneath the session directory; reject absolute paths, `..`, NUL bytes and symlink escapes.
- Verify SHA-256 before import.
- Do not execute scripts or load arbitrary code from a session.
- A missing or mismatched file is a hard import error, not a silent fallback.
- Record generator version, configuration and random seed when applicable.
- No network access is required to consume a session.

## Reference implementation
Producer and validator: `genius-brain-instrument/src/genius_brain/instrument/session.py`
(`export-session`, `verify-session`). The manifest file is `session.json` at the session root.
`suggested_cmos_preset` must be one of the CMOS v1.0.0 presets: Clean Console, Punchy Bus,
Warm Tape, Broadcast, STANK FUNK. Extra `provenance` keys (seed, config, mix_report) are allowed.

## Current limitation
CMOS v1.0.0 does not parse this manifest. A future adapter or DAW-side script must implement the contract and be tested separately. The present contract enables deterministic interchange planning without claiming runtime support.
