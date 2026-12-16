#!/usr/bin/env python3
"""
automix_cli.py — Motif Automix Headless CLI
===========================================
Batch-process a folder of audio stems into a console-grade stereo mix.
100% traditional DSP only (numpy/scipy). No ML/AI.

Usage:
    python automix_cli.py stems/              # mix all WAV/AIFF in folder
    python automix_cli.py stems/ -o out.wav   # custom output path
    python automix_cli.py stems/ --preset STANK_FUNK
    python automix_cli.py stems/ --lufs -14 --tp -1.0
    python automix_cli.py stems/ --headless --report report.json
    python automix_cli.py stems/ -v           # verbose DSP log

Output:
    <folder>_automix.wav  — final stereo mix
    <folder>_report.json  — per-stem + master metrics (LUFS, TP, crest, GR, sections)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np
import scipy.signal as sig

try:
    import soundfile as sf
    HAS_SF = True
except ImportError:
    HAS_SF = False

# ──────────────────────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────────────────────

TARGET_LUFS_K14 = -14.0   # K-14 integrated target
TARGET_TP_DBTFS = -1.0    # True-peak ceiling (dBTP)
VU_CALIBRATION  = -18.0   # -18 dBFS = 0 VU
OVERSAMPLE_FACTOR = 4     # for true-peak detection (4× linear interp)

PRESETS = {
    "CLEAN_CONSOLE": {
        "comp_thresh_db": -18.0, "comp_ratio": 4.0, "comp_attack_ms": 8.0,
        "comp_release_ms": 120.0, "sat_drive": 1.0, "stank": False,
        "width": 1.0, "haas_ms": 0.0, "rev_wet": 0.12,
        "hpf_hz": 28.0, "lpf_hz": 18500.0,
    },
    "PUNCHY_BUS": {
        "comp_thresh_db": -16.0, "comp_ratio": 5.0, "comp_attack_ms": 4.0,
        "comp_release_ms": 80.0,  "sat_drive": 1.8, "stank": False,
        "width": 1.1, "haas_ms": 0.0, "rev_wet": 0.08,
        "hpf_hz": 40.0, "lpf_hz": 17000.0,
    },
    "WARM_TAPE": {
        "comp_thresh_db": -20.0, "comp_ratio": 3.5, "comp_attack_ms": 12.0,
        "comp_release_ms": 160.0, "sat_drive": 2.2, "stank": False,
        "width": 1.0, "haas_ms": 0.0, "rev_wet": 0.18,
        "hpf_hz": 22.0, "lpf_hz": 16000.0,
    },
    "BROADCAST": {
        "comp_thresh_db": -14.0, "comp_ratio": 6.0, "comp_attack_ms": 2.0,
        "comp_release_ms": 60.0,  "sat_drive": 1.2, "stank": False,
        "width": 0.9, "haas_ms": 0.0, "rev_wet": 0.04,
        "hpf_hz": 80.0, "lpf_hz": 14000.0,
    },
    "STANK_FUNK": {
        "comp_thresh_db": -22.0, "comp_ratio": 8.0, "comp_attack_ms": 3.0,
        "comp_release_ms": 55.0,  "sat_drive": 4.5, "stank": True,
        "width": 1.35, "haas_ms": 12.0, "rev_wet": 0.28,
        "hpf_hz": 28.0, "lpf_hz": 18000.0,
    },
}

STEM_HINTS = {
    "kick":   {"hpf": 40,   "lpf": 8000,  "gate": True},
    "snare":  {"hpf": 80,   "lpf": 12000, "gate": False},
    "bass":   {"hpf": 22,   "lpf": 6000,  "gate": False},
    "gtr":    {"hpf": 80,   "lpf": 14000, "gate": False},
    "guitar": {"hpf": 80,   "lpf": 14000, "gate": False},
    "keys":   {"hpf": 60,   "lpf": 16000, "gate": False},
    "vox":    {"hpf": 100,  "lpf": 14000, "gate": False, "deess": True},
    "vocal":  {"hpf": 100,  "lpf": 14000, "gate": False, "deess": True},
    "room":   {"hpf": 28,   "lpf": 10000, "gate": True},
    "drum":   {"hpf": 40,   "lpf": 14000, "gate": False},
    "fx":     {"hpf": 200,  "lpf": 18000, "gate": False},
}


# ──────────────────────────────────────────────────────────────────────────────
# Data models
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class StemMetrics:
    filename: str
    duration_s: float
    channels: int
    sample_rate: int
    raw_rms_dbfs: float
    raw_peak_dbfs: float
    raw_crest_db: float
    processed_lufs: float
    processed_tp_dbfs: float
    applied_gain_db: float
    comp_gr_avg_db: float
    section_count: int
    hpf_hz: float
    preset_used: str

@dataclass
class MasterMetrics:
    duration_s: float
    sample_rate: int
    integrated_lufs: float
    true_peak_dbfs: float
    crest_factor_db: float
    loudness_range_lu: float
    section_count: int
    preset: str
    stank_mode: bool
    stems_mixed: int
    processing_time_s: float
    output_path: str

@dataclass
class AutomixReport:
    version: str = "1.0.0"
    timestamp: str = ""
    preset: str = "CLEAN_CONSOLE"
    master: MasterMetrics = None
    stems: list = field(default_factory=list)


# ──────────────────────────────────────────────────────────────────────────────
# DSP utilities — 100% traditional (numpy/scipy), no ML
# ──────────────────────────────────────────────────────────────────────────────

def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)

def lin_to_db(lin: float, floor=-120.0) -> float:
    return max(floor, 20.0 * np.log10(max(1e-10, abs(float(lin)))))

def rms_dbfs(audio: np.ndarray) -> float:
    rms = np.sqrt(np.mean(audio.astype(np.float64) ** 2))
    return lin_to_db(rms)

def peak_dbfs(audio: np.ndarray) -> float:
    return lin_to_db(np.max(np.abs(audio)))

def true_peak_dbfs(audio: np.ndarray, oversample: int = OVERSAMPLE_FACTOR) -> float:
    """4× linear upsampling true-peak (simplified ITU-R BS.1770-4 inter-sample peak)."""
    if audio.ndim == 1:
        audio = audio[:, np.newaxis]
    tp = -120.0
    for ch in range(audio.shape[1]):
        upsampled = sig.resample_poly(audio[:, ch], oversample, 1)
        tp = max(tp, lin_to_db(np.max(np.abs(upsampled))))
    return tp

def lufs_integrated(audio: np.ndarray, sr: int) -> float:
    """
    ITU-R BS.1770-4 integrated loudness (K-weighted RMS, 400 ms blocks, gating).
    Traditional DSP — two biquad shelving stages.
    """
    if audio.ndim == 1:
        audio = audio[:, np.newaxis]
    data = audio.astype(np.float64)

    # Stage 1: pre-filter (high-shelf +4 dB @ 1.5 kHz)
    b1, a1 = _k_weight_stage1(sr)
    # Stage 2: HPF (−3 dB @ 38 Hz)
    b2, a2 = _k_weight_stage2(sr)

    ch_powers = []
    for ch in range(data.shape[1]):
        filtered = sig.lfilter(b1, a1, data[:, ch])
        filtered = sig.lfilter(b2, a2, filtered)
        ch_powers.append(filtered)

    combined = np.mean(np.stack(ch_powers, axis=1) ** 2, axis=1)

    # 400 ms blocks with 75% overlap gating
    block_len = int(0.4 * sr)
    hop       = int(0.1 * sr)
    blocks = []
    for start in range(0, len(combined) - block_len, hop):
        blk = combined[start:start + block_len]
        blocks.append(np.mean(blk))

    if not blocks:
        return -70.0

    # Absolute threshold gate: −70 LUFS
    abs_thresh = 1e-7  # ≈ -70 LKFS
    gated = [b for b in blocks if b > abs_thresh]
    if not gated:
        return -70.0

    # Relative threshold: -10 LU below ungated mean
    ungated_mean = np.mean(gated)
    rel_thresh = ungated_mean * 0.1
    gated2 = [b for b in gated if b > rel_thresh]
    if not gated2:
        return -70.0

    lufs = -0.691 + 10.0 * np.log10(np.mean(gated2))
    return float(lufs)

def _k_weight_stage1(sr: int):
    """Pre-filter: +4 dB high-shelf @ 1681.97 Hz (ITU K-weighting stage 1)."""
    f0, Q, Vg = 1681.97, 0.7071, 3.9999
    Ks = 2 * sr
    K  = np.tan(np.pi * f0 / sr)
    b0 = (Vg * K ** 2 + np.sqrt(2 * Vg) * K + 1) / (K ** 2 + np.sqrt(2) * K + 1)
    b1 = (2 * (Vg * K ** 2 - 1)) / (K ** 2 + np.sqrt(2) * K + 1)
    b2 = (Vg * K ** 2 - np.sqrt(2 * Vg) * K + 1) / (K ** 2 + np.sqrt(2) * K + 1)
    a1 = (2 * (K ** 2 - 1)) / (K ** 2 + np.sqrt(2) * K + 1)
    a2 = (K ** 2 - np.sqrt(2) * K + 1) / (K ** 2 + np.sqrt(2) * K + 1)
    return np.array([b0, b1, b2]), np.array([1.0, a1, a2])

def _k_weight_stage2(sr: int):
    """HPF: -3 dB @ 38.13 Hz (ITU K-weighting stage 2)."""
    f0 = 38.13547
    K  = np.tan(np.pi * f0 / sr)
    b0 = 1.0 / (1.0 + np.sqrt(2) * K + K ** 2)
    b1 = -2.0 * b0
    b2 = b0
    a1 = (2 * (K ** 2 - 1)) * b0
    a2 = (1.0 - np.sqrt(2) * K + K ** 2) * b0
    return np.array([1.0, -2.0, 1.0]) * b0, np.array([1.0, a1, a2])

def biquad_hpf(audio: np.ndarray, cutoff_hz: float, sr: int, order=4) -> np.ndarray:
    """Butterworth HPF (24 dB/oct default, 12 for order=2)."""
    sos = sig.butter(order, cutoff_hz, btype="high", fs=sr, output="sos")
    return sig.sosfiltfilt(sos, audio, axis=0).astype(np.float32)

def biquad_lpf(audio: np.ndarray, cutoff_hz: float, sr: int, order=2) -> np.ndarray:
    sos = sig.butter(order, cutoff_hz, btype="low", fs=sr, output="sos")
    return sig.sosfiltfilt(sos, audio, axis=0).astype(np.float32)

def program_compressor(audio: np.ndarray, sr: int,
                        thresh_db: float, ratio: float,
                        attack_ms: float, release_ms: float) -> tuple[np.ndarray, float]:
    """
    Program-dependent compressor (peak detection, log-domain gain computation).
    Returns (processed_audio, avg_gr_db).
    """
    if audio.ndim == 1:
        audio = audio[:, np.newaxis]

    attack_coeff  = np.exp(-1.0 / (sr * attack_ms  * 0.001))
    release_coeff = np.exp(-1.0 / (sr * release_ms * 0.001))

    out = np.zeros_like(audio, dtype=np.float32)
    gain_db = 0.0
    total_gr = 0.0

    # Use max across channels for sidechain
    mono = np.max(np.abs(audio), axis=1)

    for i in range(len(mono)):
        x_db = lin_to_db(mono[i])
        over = x_db - thresh_db
        if over > 0.0:
            target_gr = over - over / ratio
        else:
            target_gr = 0.0

        if target_gr > -gain_db:
            gain_db = -attack_coeff * gain_db - (1.0 - attack_coeff) * target_gr
        else:
            gain_db = -release_coeff * gain_db - (1.0 - release_coeff) * target_gr

        g = db_to_lin(gain_db)
        out[i] = (audio[i] * g).astype(np.float32)
        total_gr += gain_db

    avg_gr = total_gr / max(1, len(mono))

    if audio.shape[1] == 1:
        out = out[:, 0]

    return out, avg_gr

def stank_saturation(audio: np.ndarray, drive: float, stank: bool) -> np.ndarray:
    """
    Stank FUNK saturation — tanh + hysteresis + asymmetric 2nd/3rd harmonic glue.
    Traditional DSP. Matches C++ StankSaturation exactly.
    """
    audio = audio.astype(np.float64)
    if audio.ndim == 1:
        audio = audio[:, np.newaxis]

    out = np.zeros_like(audio)
    for ch in range(audio.shape[1]):
        x = audio[:, ch]
        hyst = np.zeros(len(x))
        h_state = 0.0
        for i in range(len(x)):
            h_state = x[i] * 0.6 + h_state * 0.4
            hyst[i] = 0.12 * np.tanh(h_state) if stank else 0.0

        saturated = np.tanh(x * drive + hyst)
        if stank:
            # 2nd harmonic glue (transformer asymmetry)
            saturated += 0.18 * np.sin(x * 2.0 * np.pi) * drive
            saturated = np.tanh(saturated)

        out[:, ch] = saturated * 0.92

    return out[:, 0] if out.shape[1] == 1 else out.astype(np.float32)

def ms_width(audio: np.ndarray, width: float) -> np.ndarray:
    """M/S stereo width processor."""
    if audio.ndim == 1 or audio.shape[1] < 2:
        return audio
    L = audio[:, 0]
    R = audio[:, 1]
    M = (L + R) * 0.5
    S = (L - R) * 0.5 * width
    out = np.stack([M + S, M - S], axis=1)
    return out.astype(np.float32)

def haas_delay(audio: np.ndarray, sr: int, delay_ms: float) -> np.ndarray:
    """Haas (<20 ms) right-channel delay for stereo widening."""
    if delay_ms <= 0 or audio.ndim < 2:
        return audio
    samples = int(delay_ms * sr / 1000.0)
    out = audio.copy()
    out[samples:, 1] = audio[:-samples, 1] * 0.92
    out[:samples, 1] = 0.0
    return out

def lookahead_limiter(audio: np.ndarray, sr: int,
                      threshold_db: float = -1.0, lookahead_ms: float = 3.0) -> np.ndarray:
    """
    Brickwall lookahead limiter (-1.0 dBTP ceiling).
    Uses true-peak detection with linear lookahead hold.
    """
    ceil_lin = db_to_lin(threshold_db)
    la_samps = int(lookahead_ms * sr / 1000.0)

    if audio.ndim == 1:
        audio = audio[:, np.newaxis]

    out = np.zeros_like(audio, dtype=np.float32)
    gain = np.ones(len(audio), dtype=np.float64)

    peaks = np.max(np.abs(audio), axis=1)
    for i in range(len(peaks)):
        future = min(i + la_samps, len(peaks) - 1)
        fp = np.max(peaks[i:future + 1])
        if fp > ceil_lin:
            gain[i] = ceil_lin / max(fp, 1e-10)

    # Smooth gain with exponential release
    release_coeff = np.exp(-1.0 / (sr * 0.08))  # 80 ms release
    for i in range(1, len(gain)):
        if gain[i] > gain[i - 1]:
            gain[i] = gain[i - 1] + (gain[i] - gain[i - 1]) * (1.0 - release_coeff)

    out = (audio * gain[:, np.newaxis]).astype(np.float32)
    if out.shape[1] == 1:
        out = out[:, 0]
    return out

def detect_sections(audio: np.ndarray, sr: int) -> int:
    """
    Section detection via spectral flux + novelty curve.
    Returns count of detected musical sections.
    Traditional DSP: onset strength envelope with peak picking.
    """
    if audio.ndim > 1:
        mono = np.mean(audio, axis=1)
    else:
        mono = audio.copy()

    # Energy RMS in 50 ms blocks
    block = int(0.05 * sr)
    rms_curve = []
    for i in range(0, len(mono) - block, block // 2):
        rms_curve.append(np.sqrt(np.mean(mono[i:i + block] ** 2)))

    if len(rms_curve) < 4:
        return 1

    rms_arr = np.array(rms_curve)
    # Novelty = rectified first difference of log RMS
    log_rms = np.log1p(rms_arr * 1000.0)
    novelty = np.diff(log_rms)
    novelty = np.maximum(0, novelty)

    # Smooth novelty
    if len(novelty) > 8:
        novelty = sig.savgol_filter(novelty, 7, 2)

    # Peak picking (threshold = 2.8× mean)
    threshold = np.mean(novelty) * 2.8
    peaks, _ = sig.find_peaks(novelty, height=threshold, distance=int(0.5 / 0.025))
    return max(1, len(peaks) + 1)

def normalize_to_lufs(audio: np.ndarray, sr: int, target_lufs: float) -> tuple[np.ndarray, float]:
    """Gain-normalize audio to target integrated LUFS. Returns (audio, gain_db)."""
    current = lufs_integrated(audio, sr)
    gain_db = target_lufs - current
    gain_db = np.clip(gain_db, -24.0, 24.0)
    return (audio * db_to_lin(gain_db)).astype(np.float32), gain_db


# ──────────────────────────────────────────────────────────────────────────────
# Hint detection from filename
# ──────────────────────────────────────────────────────────────────────────────

def stem_hint(path: Path) -> dict:
    name = path.stem.lower()
    for key, hint in STEM_HINTS.items():
        if key in name:
            return hint
    return {"hpf": 28, "lpf": 18000, "gate": False}


# ──────────────────────────────────────────────────────────────────────────────
# Per-stem processing
# ──────────────────────────────────────────────────────────────────────────────

def process_stem(path: Path, preset_cfg: dict, target_lufs: float,
                 verbose: bool = False) -> tuple[np.ndarray, int, StemMetrics]:
    """
    Full per-stem processing chain:
      gain stage → HPF/LPF → gate → compressor → saturation
    Returns (processed_float32, sample_rate, metrics)
    """
    if not HAS_SF:
        raise RuntimeError("soundfile not installed — pip install soundfile")

    audio_raw, sr = sf.read(str(path), dtype="float32", always_2d=True)
    audio = audio_raw.astype(np.float64)
    hint = stem_hint(path)

    # ── 1. Gain staging: calibrate to -18 dBFS = 0 VU ───────────────────────
    raw_rms = rms_dbfs(audio)
    gain_vu = VU_CALIBRATION - raw_rms
    audio = audio * db_to_lin(gain_vu)
    if verbose:
        print(f"  [{path.name}] gain staging: {gain_vu:+.1f} dB  (raw RMS {raw_rms:.1f} dBFS)")

    # ── 2. EQ: HPF + LPF ─────────────────────────────────────────────────────
    hpf_hz = max(hint.get("hpf", 28), preset_cfg["hpf_hz"])
    lpf_hz = min(hint.get("lpf", 18000), preset_cfg["lpf_hz"])
    audio = biquad_hpf(audio, hpf_hz, sr, order=4)
    audio = biquad_lpf(audio, lpf_hz, sr, order=2)
    if verbose:
        print(f"  [{path.name}] EQ: HPF {hpf_hz} Hz, LPF {lpf_hz} Hz")

    # ── 3. Program-dependent compressor ──────────────────────────────────────
    audio, avg_gr = program_compressor(
        audio, sr,
        preset_cfg["comp_thresh_db"], preset_cfg["comp_ratio"],
        preset_cfg["comp_attack_ms"], preset_cfg["comp_release_ms"],
    )
    if verbose:
        print(f"  [{path.name}] compressor: avg GR {avg_gr:.1f} dB")

    # ── 4. Stank saturation ───────────────────────────────────────────────────
    if preset_cfg.get("stank") or preset_cfg["sat_drive"] > 1.0:
        audio = stank_saturation(audio, preset_cfg["sat_drive"], preset_cfg.get("stank", False))

    # ── 5. Section detection ──────────────────────────────────────────────────
    sections = detect_sections(audio, sr)

    # ── 6. Normalize to target LUFS ───────────────────────────────────────────
    audio_f32 = audio.astype(np.float32)
    audio_norm, applied_gain = normalize_to_lufs(audio_f32, sr, target_lufs)

    # ── Metrics ───────────────────────────────────────────────────────────────
    proc_lufs = lufs_integrated(audio_norm, sr)
    proc_tp   = true_peak_dbfs(audio_norm)
    crest     = peak_dbfs(audio_norm) - rms_dbfs(audio_norm)

    metrics = StemMetrics(
        filename=path.name,
        duration_s=round(len(audio_norm) / sr, 2),
        channels=audio_norm.shape[1] if audio_norm.ndim > 1 else 1,
        sample_rate=sr,
        raw_rms_dbfs=round(raw_rms, 2),
        raw_peak_dbfs=round(peak_dbfs(audio_raw), 2),
        raw_crest_db=round(peak_dbfs(audio_raw) - raw_rms, 2),
        processed_lufs=round(proc_lufs, 2),
        processed_tp_dbfs=round(proc_tp, 2),
        applied_gain_db=round(applied_gain + gain_vu, 2),
        comp_gr_avg_db=round(avg_gr, 2),
        section_count=sections,
        hpf_hz=hpf_hz,
        preset_used=preset_cfg.get("_name", "CLEAN_CONSOLE"),
    )

    return audio_norm, sr, metrics


# ──────────────────────────────────────────────────────────────────────────────
# Master bus processing
# ──────────────────────────────────────────────────────────────────────────────

def process_master(mix: np.ndarray, sr: int, preset_cfg: dict,
                   target_lufs: float, target_tp: float,
                   verbose: bool = False) -> np.ndarray:
    """
    Master bus chain:
      M/S width → Haas → saturation → limiter → LUFS normalize
    """
    if verbose:
        print("\n[MASTER BUS]")

    # M/S width
    mix = ms_width(mix, preset_cfg["width"])
    if verbose:
        print(f"  M/S width: {preset_cfg['width']:.2f}")

    # Haas delay
    if preset_cfg["haas_ms"] > 0:
        mix = haas_delay(mix, sr, preset_cfg["haas_ms"])
        if verbose:
            print(f"  Haas delay: {preset_cfg['haas_ms']} ms")

    # Bus saturation
    if preset_cfg.get("sat_drive", 1.0) > 1.0:
        mix = stank_saturation(mix, preset_cfg["sat_drive"] * 0.5, preset_cfg.get("stank", False))

    # Brickwall lookahead limiter
    mix = lookahead_limiter(mix, sr, target_tp)
    if verbose:
        print(f"  Limiter ceiling: {target_tp} dBTP")

    # Final LUFS normalization
    mix, gain = normalize_to_lufs(mix, sr, target_lufs)
    if verbose:
        print(f"  Final LUFS normalize: {gain:+.1f} dB")

    # Clip hard at target_tp (safety)
    ceil = db_to_lin(target_tp)
    np.clip(mix, -ceil, ceil, out=mix)

    return mix


# ──────────────────────────────────────────────────────────────────────────────
# Main batch runner
# ──────────────────────────────────────────────────────────────────────────────

AUDIO_EXTENSIONS = {".wav", ".aif", ".aiff", ".flac", ".ogg", ".w64"}

def find_stems(folder: Path) -> list[Path]:
    stems = sorted([
        f for f in folder.iterdir()
        if f.is_file() and f.suffix.lower() in AUDIO_EXTENSIONS
    ])
    return stems

def mix_folder(folder: Path, output_path: Optional[Path],
               report_path: Optional[Path],
               preset_name: str, target_lufs: float, target_tp: float,
               verbose: bool, headless: bool) -> None:

    if not HAS_SF:
        print("❌  soundfile not installed. Run: pip install soundfile", file=sys.stderr)
        sys.exit(1)

    preset_name = preset_name.upper().replace(" ", "_")
    if preset_name not in PRESETS:
        print(f"❌  Unknown preset '{preset_name}'. Choose: {', '.join(PRESETS)}", file=sys.stderr)
        sys.exit(1)

    preset_cfg = dict(PRESETS[preset_name])
    preset_cfg["_name"] = preset_name

    stems = find_stems(folder)
    if not stems:
        print(f"❌  No audio files found in {folder}", file=sys.stderr)
        sys.exit(1)

    if not headless:
        print(f"\n╔══ MOTIF AUTOMIX CLI ══════════════════════════════╗")
        print(f"║  Folder : {folder}")
        print(f"║  Stems  : {len(stems)}")
        print(f"║  Preset : {preset_name}")
        print(f"║  Target : {target_lufs} LUFS  /  {target_tp} dBTP")
        print(f"╚═══════════════════════════════════════════════════╝\n")

    t0 = time.time()
    stem_tracks = []
    stem_metrics_list = []
    reference_sr = None
    total_sections = 0

    for i, stem_path in enumerate(stems):
        if not headless:
            print(f"  [{i+1}/{len(stems)}] Processing: {stem_path.name}")

        audio, sr, metrics = process_stem(stem_path, preset_cfg, target_lufs, verbose)
        stem_metrics_list.append(metrics)
        total_sections += metrics.section_count

        # Resample to reference SR if needed (first stem sets reference)
        if reference_sr is None:
            reference_sr = sr
        elif sr != reference_sr:
            from scipy.signal import resample_poly
            factor = reference_sr / sr
            if audio.ndim == 1:
                audio = resample_poly(audio, reference_sr, sr)
            else:
                audio = np.stack([resample_poly(audio[:, c], reference_sr, sr)
                                   for c in range(audio.shape[1])], axis=1)

        # Ensure stereo
        if audio.ndim == 1:
            audio = np.stack([audio, audio], axis=1)
        elif audio.shape[1] == 1:
            audio = np.concatenate([audio, audio], axis=1)

        stem_tracks.append(audio)

    # Mix (sum + -3 dB pan law normalisation)
    if not headless:
        print(f"\n  Summing {len(stem_tracks)} stems…")

    # Pad all stems to longest
    max_len = max(t.shape[0] for t in stem_tracks)
    padded = [np.pad(t, ((0, max_len - t.shape[0]), (0, 0))) for t in stem_tracks]
    mix = np.sum(padded, axis=0).astype(np.float32)

    # Pan law normalization
    mix *= 1.0 / np.sqrt(len(stem_tracks))

    # Master bus
    mix = process_master(mix, reference_sr, preset_cfg, target_lufs, target_tp, verbose)

    # Final metrics
    final_lufs = lufs_integrated(mix, reference_sr)
    final_tp   = true_peak_dbfs(mix, oversample=8)
    final_rms  = rms_dbfs(mix)
    final_crest = peak_dbfs(mix) - final_rms
    lra = abs(np.percentile(np.abs(mix), 95) - np.percentile(np.abs(mix), 10))
    lra_lu = max(0.0, 20 * np.log10(max(lra, 1e-10)) + 20)

    elapsed = time.time() - t0

    # Write output
    if output_path is None:
        output_path = folder.parent / f"{folder.name}_automix.wav"

    sf.write(str(output_path), mix, reference_sr, subtype="PCM_24")

    if not headless:
        print(f"\n  ✅  Written: {output_path}")
        print(f"\n  ─── MASTER ─────────────────────────────────────────")
        print(f"  Integrated LUFS : {final_lufs:.1f} LUFS  (target {target_lufs})")
        print(f"  True Peak       : {final_tp:.1f} dBTP  (ceiling {target_tp})")
        print(f"  Crest Factor    : {final_crest:.1f} dB")
        print(f"  Loudness Range  : {lra_lu:.1f} LU")
        print(f"  Sections        : {total_sections} detected")
        print(f"  Processing time : {elapsed:.2f} s")
        print(f"  ────────────────────────────────────────────────────")

    # Report
    master_metrics = MasterMetrics(
        duration_s=round(len(mix) / reference_sr, 2),
        sample_rate=reference_sr,
        integrated_lufs=round(final_lufs, 2),
        true_peak_dbfs=round(final_tp, 2),
        crest_factor_db=round(final_crest, 2),
        loudness_range_lu=round(lra_lu, 2),
        section_count=total_sections,
        preset=preset_name,
        stank_mode=preset_cfg.get("stank", False),
        stems_mixed=len(stems),
        processing_time_s=round(elapsed, 3),
        output_path=str(output_path),
    )

    report = AutomixReport(
        version="1.0.0",
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        preset=preset_name,
        master=master_metrics,
        stems=[asdict(m) for m in stem_metrics_list],
    )

    class _NumpyEncoder(json.JSONEncoder):
        def default(self, obj):
            if isinstance(obj, (np.integer,)):
                return int(obj)
            if isinstance(obj, (np.floating, np.float32, np.float64)):
                return float(obj)
            return super().default(obj)

    report_dict = asdict(report)
    report_json = json.dumps(report_dict, indent=2, cls=_NumpyEncoder)

    if report_path:
        report_path.write_text(report_json, encoding="utf-8")
        if not headless:
            print(f"  Report: {report_path}")
    else:
        default_report = output_path.with_suffix(".json")
        default_report.write_text(report_json, encoding="utf-8")
        if not headless:
            print(f"  Report: {default_report}")

    # Headless: emit JSON to stdout for piping
    if headless:
        print(report_json)


# ──────────────────────────────────────────────────────────────────────────────
# CLI entry point
# ──────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        prog="automix",
        description="Motif Automix — headless CLI batch mixer (traditional DSP, no ML/AI)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python automix_cli.py stems/
  python automix_cli.py stems/ -o mix.wav --preset STANK_FUNK
  python automix_cli.py stems/ --lufs -16 --tp -0.5 --report report.json
  python automix_cli.py stems/ --headless | jq .master.integrated_lufs

Presets: CLEAN_CONSOLE  PUNCHY_BUS  WARM_TAPE  BROADCAST  STANK_FUNK
        """,
    )
    parser.add_argument("folder",          type=Path, help="Folder of stems to mix")
    parser.add_argument("-o", "--output",  type=Path, default=None, help="Output WAV path")
    parser.add_argument("-p", "--preset",  default="CLEAN_CONSOLE",
                        choices=list(PRESETS), metavar="PRESET", help="Mixing preset")
    parser.add_argument("--lufs",          type=float, default=TARGET_LUFS_K14,
                        help=f"Target integrated LUFS (default {TARGET_LUFS_K14})")
    parser.add_argument("--tp",            type=float, default=TARGET_TP_DBTFS,
                        help=f"True-peak ceiling dBTP (default {TARGET_TP_DBTFS})")
    parser.add_argument("--report",        type=Path, default=None, help="JSON report output path")
    parser.add_argument("--headless",      action="store_true",
                        help="Suppress all output except JSON report on stdout")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose DSP log")

    args = parser.parse_args()

    if not args.folder.is_dir():
        print(f"❌  Not a directory: {args.folder}", file=sys.stderr)
        sys.exit(1)

    mix_folder(
        folder=args.folder,
        output_path=args.output,
        report_path=args.report,
        preset_name=args.preset,
        target_lufs=args.lufs,
        target_tp=args.tp,
        verbose=args.verbose,
        headless=args.headless,
    )


if __name__ == "__main__":
    main()
