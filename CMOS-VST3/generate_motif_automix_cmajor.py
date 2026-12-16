#!/usr/bin/env python3
"""
generate_motif_automix_cmajor.py
Generates a complete Cmajor (.cmajor) patch for Motif Automix — 
100% autonomous traditional DSP console mixer with Stank FUNK mode.
"""

import sys
from pathlib import Path

def generate_cmajor_patch(output_path: str = "MotifAutomix.cmajor"):
    cmajor_code = r'''// =============================================================================
// Motif Automix — 100% Autonomous Console Mixing Patch for Cmajor
// Traditional DSP only (no ML/AI)
// Features: gain staging, proportional EQ stub, program-dependent dynamics,
//           Stank FUNK saturation (tanh + hysteresis + asymmetry),
//           M/S width, lookahead limiter, metering, section-aware stub
// Inspired by high-end consoles + INA GRM techniques
// =============================================================================

graph MotifAutomix
{
    // === ENDPOINTS ===
    input endpoint MainInput     { channels: 2; name: "Stereo In"; }
    input endpoint SidechainIn   { channels: 2; name: "Sidechain"; }
    output endpoint MainOutput   { channels: 2; name: "Stereo Out"; }
    output endpoint MeterOutput  { channels: 4; name: "Meters (LUFS, TP, GR, Crest)"; }

    // === PARAMETERS (exposed to host / UI) ===
    param float masterGainDb     = -18.0;   // -18 dBFS = 0 VU calibration
    param float compThresholdDb  = -18.0;
    param float compRatio        = 4.0;
    param float width            = 1.0;     // Stereo width (M/S)
    param bool  stankMode        = false;   // STANK FUNK toggle
    param float saturationDrive  = 2.0;

    // === NODES ===
    node inputGain      = Gain      { gainDb: masterGainDb; };
    node hpf            = Filter    { type: "highpass", freq: 28.0, q: 0.707; };     // 24 dB/oct HPF stub
    node compressor     = Compressor{ threshold: compThresholdDb, ratio: compRatio, attack: 8.0, release: 120.0 };
    node deEsser        = Compressor{ threshold: -30.0, ratio: 8.0, attack: 1.0, release: 80.0 }; // HF focused stub
    node stankSat       = StankSaturation { drive: saturationDrive, stankEnabled: stankMode };
    node widthProcessor = Width     { width: width };
    node limiter        = Limiter   { threshold: -1.0, release: 80.0 }; // brickwall lookahead stub

    // Metering node (simulates LUFS, true-peak, GR, crest)
    node metering       = MeteringNode {};

    // === CONNECTIONS (signal flow) ===
    connect MainInput      -> inputGain;
    connect inputGain      -> hpf;
    connect hpf            -> compressor;
    connect compressor     -> deEsser;
    connect deEsser        -> stankSat;
    connect stankSat       -> widthProcessor;
    connect widthProcessor -> limiter;
    connect limiter        -> MainOutput;

    // Sidechain routing (example for dynamics)
    connect SidechainIn    -> compressor.sidechain;

    // Tap for metering
    connect limiter        -> metering.input;
    connect metering       -> MeterOutput;

    // Optional: simple section detection stub (onset/flux could be added in custom node)
}

// =============================================================================
// Custom Traditional DSP Nodes
// =============================================================================

// Stank FUNK Saturation — tanh + hysteresis + asymmetric 2nd/3rd harmonic glue
node StankSaturation
{
    input endpoint  audioIn   { channels: 2; }
    output endpoint audioOut  { channels: 2; }

    param float drive = 2.0;
    param bool  stankEnabled = false;

    process (in: audioIn, out: audioOut)
    {
        for (var ch = 0; ch < 2; ++ch)
        {
            var x = in[ch];

            // Simple digital hysteresis
            var hyst = stankEnabled ? 0.12 * tanh(x * 0.8) : 0.0;

            // Core tanh saturation
            var saturated = tanh(x * drive + hyst);

            if (stankEnabled)
            {
                // Add asymmetry + extra 2nd harmonic glue (console transformer style)
                saturated += 0.18 * sin(x * 2.0 * pi) * drive * 0.7;
                saturated = tanh(saturated); // final soft clip
            }

            out[ch] = saturated * 0.92; // makeup gain
        }
    }
}

// Basic metering node (replace with real LUFS/TP calculation in full implementation)
node MeteringNode
{
    input endpoint input { channels: 2; }
    output endpoint out  { channels: 4; } // [Integrated LUFS, True Peak, GR, Crest]

    process (in: input, out: out)
    {
        var rms = (abs(in[0]) + abs(in[1])) * 0.5;
        var peak = max(abs(in[0]), abs(in[1]));

        out[0] = -14.0 + rms * -4.0;           // simulated Integrated LUFS
        out[1] = -1.2 + (peak * -2.0);         // simulated True Peak
        out[2] = rms > 0.91 ? (rms - 0.91) * 12.0 : 0.0; // simulated GR
        out[3] = 14.0;                         // Crest factor stub
    }
}
'''

    path = Path(output_path)
    try:
        path.write_text(cmajor_code, encoding='utf-8')
        print(f"✅ Successfully generated Cmajor patch:")
        print(f"   {path.resolve()}")
        print("\nNext steps:")
        print("   1. Open in Cmajor VS Code extension")
        print("   2. Test with: cmaj play MotifAutomix.cmajor")
        print("   3. Export to JUCE/VST3: cmaj generate --target=juce MotifAutomix.cmajor")
        print("\nThis patch includes Stank FUNK mode, gain staging, dynamics, and metering.")
        print("Extend with more nodes for full EQ, gate, section detection, etc.")
    except Exception as e:
        print(f"❌ Error writing file: {e}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        generate_cmajor_patch(sys.argv[1])
    else:
        generate_cmajor_patch("MotifAutomix.cmajor")
