# CMOS + Genius Brain — Unified Intelligent Music Instrument

**Integration foundation:** v0.2 (2026-12-16)  
**Status:** source-preserving integration package; not yet a single compiled plugin.

This package brings together two complementary projects:

- **CMOS-VST3**: native JUCE/C++ real-time audio processing and Motif-style automatic mixing DSP.
- **Genius Brain Instrument**: Python musical planning, composition, voicing, flow generation, MIDI/WAV export, provenance, and offline mixing/sound-design workflows.

The intended product is a single intelligent music-production system: Genius Brain plans and generates musical material; CMOS performs real-time audio processing inside a DAW.

## Important status distinction

This v0.1 package preserves both uploaded source trees and adds an integration contract and implementation plan. It does **not** yet connect Python to the JUCE plugin at runtime, add a unified GUI, or create a finished installer.

The current CMOS plugin is a stereo audio effect (`acceptsMidi() == false`, `producesMidi() == false`). Although its documentation describes input stems, the inspected processor exposes a stereo main input and stereo output, not a multi-track DAW mixer. The first safe integration should therefore use a DAW-mediated workflow rather than calling Python from the audio callback.

## v0.2 addition: session export (milestone U02, Genius Brain side)

`python -m genius_brain export-session --out DIR [--key D --mode phrygian --tempo 72 --seed 7 --sr 44100]`
writes `midi/<track>.mid`, `audio/<track>.wav`, a stereo `audio/mix.wav` and `session.json`
following `integration/session-contract.md`. `python -m genius_brain verify-session DIR` is the
consumer-side check (schema, path confinement, SHA-256; any missing or mismatched file is a hard
error). Implemented in `genius-brain-instrument/src/genius_brain/instrument/session.py`, covered by
`tests/test_session.py` (19 tests; whole suite 79 passed). Same inputs give the same session id and file hashes.
Steps 4-6 of the milestone below (DAW import, CMOS insert, loudness comparison) are still manual and NOT RUN.

## Product architecture

```text
                GENIUS BRAIN (Python control plane)
      musical intent • composition • voicing • flow • MIDI
            routing • provenance • offline render/mix
                              |
                              | MIDI + WAV stems + session manifest
                              v
                         DAW / HOST
                  arrangement • track routing
                              |
                              v
                  CMOS VST3 / AU (C++ audio plane)
           real-time DSP • dynamics • saturation • stereo
                   spatial processing • limiting
                              |
                              v
                      MASTER OUTPUT
```

### Hard real-time boundary

Never run Python, model inference, filesystem access, JSON parsing, locks with unbounded waits, or network calls in `processBlock()`. The audio callback must remain bounded, allocation-free where practical, and independent of the Genius Brain process.

Genius Brain communicates through exported artifacts in v0.1. A later version may add a separately tested asynchronous control service, but it must never block the audio thread.

## What is preserved

### CMOS-VST3
- JUCE plugin processor/editor and CMake build.
- `AutoMixEngine` DSP chain and parameter state.
- Existing presets, platform build scripts, and README.

### Genius Brain Instrument
- Python package and CLI.
- Orchestrator, routing, escalation, redaction, provenance ledger.
- Composition, theory, voicing, MIDI/WAV rendering, flow and studio QA.
- Motif shaper weights and Secret Voice style data with their notices.
- Existing tests and project documentation.

## Integration contract

See `integration/session-contract.md` and `integration/session-manifest.example.json`.

The first implementation milestone should:
1. Generate a Genius Brain performance or composition.
2. Export MIDI and one or more WAV stems using the existing safe-output functions.
3. Write a manifest that records tempo, sample rate, track roles, file hashes, provenance and intended CMOS processing preset.
4. Import the MIDI/stems into a DAW.
5. Insert CMOS on the intended stereo bus or track.
6. Render and compare output against documented loudness/true-peak expectations.

The manifest is descriptive interchange data; it does not imply the current CMOS plugin can automatically load it.

## Verified audit evidence

- `genius-brain-instrument`: **79 tests passed** with pytest (60 original + 19 session-export tests).
- `ruff check src tests`: 24 findings in this tree; upstream CI reported 22 (`make lint`). None are in the new session code. NOT fixed here.
- CMOS CMake build: **NOT RUN**. JUCE 8 was not present beside the extracted source, and the archive itself does not contain JUCE.
- VST3/AU host validation: **NOT RUN**.
- Cross-project runtime integration: **NOT IMPLEMENTED** in this v0.1 package.
- Audio quality/listening validation: **NOT RUN**.

## Known gaps before a unified release

1. CMOS is currently an audio effect, not a MIDI instrument or multi-input stem mixer.
2. Genius Brain README explicitly says real-time audio output and GUI are not done.
3. Model providers are stubs; connected/remote model inference is not a verified capability.
4. Python-to-plugin communication is not implemented.
5. No unified installer, product identity, preset mapping, or DAW acceptance suite exists.
6. CMOS DSP parameter automation and Python mixer controls are not yet mapped one-to-one.
7. Neither archive alone demonstrates end-to-end operation of the combined product.

## Recommended milestones

- **U01 — Contract & reproducible builds:** freeze the interchange schema, pin JUCE, build both projects independently, retain separate CI.
- **U02 — Genius Brain export adapter (implemented in v0.2; DAW steps not run):** export role-labelled stems, MIDI, session manifest, hashes and provenance.
- **U03 — CMOS preset/parameter mapping:** define a versioned mapping from Genius Brain role/preset intent to CMOS parameters; validate ranges and defaults.
- **U04 — DAW end-to-end workflow:** load generated MIDI/stems, apply CMOS, render output, compare deterministic metadata and audio metrics.
- **U05 — Unified control surface:** one desktop workflow for intent, generation, arrangement handoff and mix settings.
- **U06 — Release qualification:** signed builds, plugin-host matrix, crash/realtime tests, listening panel, accessibility and installer tests.

## Licensing and provenance

The two original projects have separate LICENSE files and separate notices for vendored data. Preserve those notices and review compatibility before distributing a combined binary or installer. Do not assume that combining the repositories changes ownership or grants rights beyond the included licenses.
