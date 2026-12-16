# CMOS — Motif Automix VST3/AU v1.0.0

**Console Mixing Operating System**  
100% autonomous, no-touch, traditional-DSP-only mixing plugin.  
Zero machine learning. Pure console + INA GRM techniques.

---

## Requirements

| | Minimum | Recommended |
|---|---|---|
| **CMake** | 3.22 | 3.28+ |
| **JUCE** | 8.0 | 8.0+ |
| **macOS** | 10.13 (High Sierra) | 14 (Sonoma) |
| **Windows** | Windows 10 x64 | Windows 11 |
| **Compiler (macOS)** | Xcode 14 / clang 14 | Xcode 15+ |
| **Compiler (Windows)** | VS 2019 / MSVC 19.29 | VS 2022 |
| **CPU** | SSE2 | AVX2 |

---

## Quick Build

### macOS (VST3 + AU, Universal Binary)

```bash
# 1. Clone JUCE 8 next to this project
git clone --depth 1 https://github.com/juce-framework/JUCE.git ../JUCE

# 2. Build
chmod +x build_macos.sh
./build_macos.sh

# 3. Build + package .zip + .pkg installer
./build_macos.sh --pkg

# 4. Build + code-sign (requires Apple Developer account)
export CMOS_CODESIGN_ID="Developer ID Application: Your Name (TEAMID)"
export CMOS_TEAM_ID="YOURTEAMID"
./build_macos.sh --sign --pkg
```

Output: `build/CMOS_artefacts/Release/VST3/Motif Automix.vst3`  
        `build/CMOS_artefacts/Release/AU/Motif Automix.component`

### Windows (VST3)

```bat
REM 1. Clone JUCE 8 next to this project
git clone --depth 1 https://github.com/juce-framework/JUCE.git ..\JUCE

REM 2. Build
build_windows.bat

REM 3. Build + zip package
build_windows.bat pkg
```

Output: `build\CMOS_artefacts\Release\VST3\Motif Automix.vst3`

### Manual CMake (any platform)

```bash
git clone --depth 1 https://github.com/juce-framework/JUCE.git ../JUCE
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --parallel
```

Pass `-DJUCE_PATH=/custom/path` if JUCE is not at `../JUCE`.

---

## Install

### macOS
```bash
# System-wide (all users)
sudo cp -R "build/CMOS_artefacts/Release/VST3/Motif Automix.vst3" \
           "/Library/Audio/Plug-Ins/VST3/"
sudo cp -R "build/CMOS_artefacts/Release/AU/Motif Automix.component" \
           "/Library/Audio/Plug-Ins/Components/"

# Current user only
cp -R "build/CMOS_artefacts/Release/VST3/Motif Automix.vst3" \
      "~/Library/Audio/Plug-Ins/VST3/"
```

### Windows
```bat
REM Run as Administrator
xcopy /E /I /Y "build\CMOS_artefacts\Release\VST3\Motif Automix.vst3" ^
               "C:\Program Files\Common Files\VST3\Motif Automix.vst3\"
```

---

## DSP Signal Chain

```
Input Stems
    │
    ▼
[Gain Stage]  ──  -18 dBFS = 0 VU  (K-14 calibration)
    │
    ▼
[HPF / LPF]   ──  24 dB/oct @ 28 Hz  /  12 dB/oct @ 18.5 kHz
    │
    ▼
[Gate]         ──  -45 dBFS threshold, 2 ms attack, 80 ms release
    │
    ▼
[Compressor]   ──  program-dependent, ratio 4:1, soft knee 6 dB
    │
    ▼
[De-esser]     ──  8:1, 1 ms attack, 80 ms release  (HF sidechain)
    │
    ▼
[Saturation]   ──  tanh + digital hysteresis + 2nd/3rd harmonic glue
                   STANK FUNK mode: asymmetric transformer overdrive
    │
    ▼
[M/S Width]    ──  stereo image widener (0 = mono, 2 = maximum wide)
    │
    ▼
[Haas Delay]   ──  0–20 ms right-channel delay  (STANK FUNK: 12 ms)
    │
    ▼
[Plate Reverb] ──  Schroeder/Moorer inspired, wet 12–28%
    │
    ▼
[Limiter]      ──  4× oversampled lookahead brickwall, -1.0 dBTP
    │
    ▼
[Metering]     ──  ITU-R BS.1770-4 LUFS, true-peak, crest factor
    │
    ▼
   Out
```

---

## Presets

| Preset | Comp | Drive | Width | Rev | Use |
|--------|------|-------|-------|-----|-----|
| Clean Console | -18 dBFS, 4:1 | 1.8 | 1.0 | 12% | Tracking, mix bus |
| Punchy Bus    | -16 dBFS, 5:1 | 1.8 | 1.1 | 8%  | Drum bus, full mix |
| Warm Tape     | -20 dBFS, 3.5:1 | 2.2 | 1.0 | 18% | Analog warmth |
| Broadcast     | -14 dBFS, 6:1 | 1.2 | 0.9 | 4%  | Streaming, podcast |
| **STANK FUNK** | -22 dBFS, 8:1 | **4.5** | **1.35** | **28%** | Funk/soul glue |

---

## Automatable Parameters

All parameters are fully automatable via the host's automation system.

| Parameter ID | Range | Default | Unit |
|---|---|---|---|
| `masterGain` | -30 → +12 | 0.0 | dB |
| `compThresh` | -40 → 0 | -18.0 | dBFS |
| `compRatio` | 1 → 20 | 4.0 | :1 |
| `compAttack` | 0.1 → 200 | 8.0 | ms |
| `compRelease` | 10 → 1000 | 120 | ms |
| `width` | 0 → 2 | 1.0 | — |
| `satDrive` | 0.5 → 8 | 1.8 | — |
| `hpfCutoff` | 10 → 500 | 28 | Hz |
| `revWet` | 0 → 1 | 0.18 | — |
| `haasMs` | 0 → 20 | 0.0 | ms |
| `stank` | off / on | off | bool |

---

## CLI Headless Batch Mixer

```bash
# Install Python deps (once)
pip install numpy scipy soundfile

# Mix a folder of stems
python automix_cli.py stems/ --preset CLEAN_CONSOLE

# STANK FUNK mode
python automix_cli.py stems/ --preset STANK_FUNK --lufs -14 --tp -1.0

# Headless: JSON report on stdout
python automix_cli.py stems/ --headless | jq .master

# Full options
python automix_cli.py --help
```

---

## Latency

| Mode | Latency |
|---|---|
| Zero-latency path (no lookahead) | 0 samples |
| With brickwall lookahead limiter | 2048 samples @ 44.1 kHz |
| STANK FUNK mode | 4096 samples @ 44.1 kHz |

Latency is reported to the host via `getTailLengthSeconds()`.

---

## Project Structure

```
CMOS-VST3/
├── CMakeLists.txt                  ← Production build system
├── build_macos.sh                  ← macOS build + sign + pkg
├── build_windows.bat               ← Windows build + zip
├── automix_cli.py                  ← Headless batch mixer (Python)
├── generate_amorph_instrument.py   ← Amorph synth Cmajor patch
├── generate_motif_automix_cmajor.py
├── motif.json                      ← Official project spec
├── LICENSE
├── README.md
└── Source/
    ├── MotifAutomixPluginProcessor.h/cpp   ← VST3/AU host interface
    ├── MotifAutomixPluginEditor.h/cpp      ← JUCE GUI
    ├── TrackChannelComponent.h/cpp         ← Per-track strip
    ├── MasterMeterComponent.h/cpp          ← Master VU/LUFS panel
    ├── SpectrumComponent.h/cpp             ← 80-bar spectrum
    ├── GoniometerComponent.h/cpp           ← M/S Lissajous
    ├── SectionTimelineComponent.h/cpp      ← Section pills
    └── DSP/
        ├── AutoMixEngine.h
        └── AutoMixEngine.cpp               ← All DSP lives here
```

---

## License

MIT — see [LICENSE](LICENSE).

Made with the [Motif](motif.json).  
**TheRealla** — *Building tools that let computers mix like a pro engineer.*
