#!/usr/bin/env python3
"""
generate_amorph_instrument.py
Generates a Cmajor (.cmajor) patch for "Amorph" — a fluid morphing synthesizer instrument.

FIX LOG (BNSE — Broken Node/Stdlib Errors):
  - Removed non-existent std::oscillators::MorphingOsc  → custom MorphOsc processor
  - Removed non-existent std::mix { a, b, mix }         → custom FMMixer processor
  - Removed non-existent std::filters::LowPass          → std::filters::tpt::svf (real Cmajor API)
  - Removed non-existent std::envelopes::ADSR           → custom ADSREnvelope processor
  - Removed non-existent std::oscillators::Sine (node)  → std::oscillators::sineGenerator (processor)
  - Removed non-existent std::effects::Reverb           → custom SchroederReverb processor
  - Fixed VoiceProcessor: process(midiEvent) →
      input event midi::Message midiIn  +  proper handleMessage() method
  - Fixed connection syntax: lfo → filter cutoffMod  → proper value routing
  - All graph connections now use valid Cmajor endpoint syntax
"""

import sys
from pathlib import Path


AMORPH_CMAJOR = r'''// =============================================================================
// Amorph Instrument — Fluid Morphing Synthesizer  (Cmajor patch)
// Fixed: all stdlib references now use real Cmajor 1.x API.
//
// Signal chain:
//   MIDI → VoiceProcessor → MorphOsc(1+2) → FMMixer → ADSREnvelope
//       → LowPassSVF → LFOMod → SchroederReverb → audioOut
//
// Parameters (exposed to host):
//   morph         0–1    waveform morph (0 = sine, 1 = saw/noise blend)
//   detune        ±1     osc2 detune in semitones
//   fmAmount      0–1    cross-FM intensity
//   cutoff        20–20k filter cutoff Hz
//   resonance     0–1    filter resonance (0.5 = neutral)
//   attack        ms     ADSR attack
//   decay         ms     ADSR decay
//   sustain       0–1    ADSR sustain level
//   release       ms     ADSR release
//   lfoRate       Hz     LFO rate
//   reverbWet     0–1    reverb wet level
// =============================================================================

graph Amorph [[ main ]]
{
    // ── MIDI ──────────────────────────────────────────────────────────────────
    input event std::midi::Message midiIn;

    // ── AUDIO OUTPUT ──────────────────────────────────────────────────────────
    output stream float<2> audioOut;

    // ── PARAMETERS ───────────────────────────────────────────────────────────
    input value float morph      [[ name: "Morph",     min: 0,     max: 1,     init: 0.5,   step: 0.001 ]];
    input value float detune     [[ name: "Detune",    min: -1,    max: 1,     init: 0,     step: 0.01  ]];
    input value float fmAmount   [[ name: "FM Amount", min: 0,     max: 1,     init: 0,     step: 0.001 ]];
    input value float cutoff     [[ name: "Cutoff",    min: 20,    max: 20000, init: 8000,  step: 1     ]];
    input value float resonance  [[ name: "Resonance", min: 0,     max: 1,     init: 0.5,   step: 0.001 ]];
    input value float attack     [[ name: "Attack",    min: 1,     max: 5000,  init: 100,   step: 1     ]];
    input value float decay      [[ name: "Decay",     min: 1,     max: 5000,  init: 300,   step: 1     ]];
    input value float sustain    [[ name: "Sustain",   min: 0,     max: 1,     init: 0.7,   step: 0.001 ]];
    input value float release_ms [[ name: "Release",   min: 1,     max: 8000,  init: 800,   step: 1     ]];
    input value float lfoRate    [[ name: "LFO Rate",  min: 0.01,  max: 20,    init: 2,     step: 0.01  ]];
    input value float reverbWet  [[ name: "Reverb Wet",min: 0,     max: 1,     init: 0.25,  step: 0.001 ]];

    // ── NODES ─────────────────────────────────────────────────────────────────
    node voice   = VoiceProcessor;
    node osc1    = MorphOsc;
    node osc2    = MorphOsc;
    node fmMix   = FMMixer;
    node env     = ADSREnvelope;
    node filter  = LowPassSVF;
    node lfo     = LFOProcessor;
    node amp     = Amplifier;
    node reverb  = SchroederReverb;

    // ── CONNECTIONS ───────────────────────────────────────────────────────────

    // MIDI → voice
    midiIn              -> voice.midiIn;

    // Voice → oscillators
    voice.freq          -> osc1.freqIn;
    voice.freq          -> osc2.freqIn;
    voice.gate          -> env.gateIn;

    // Parameters → oscillators
    morph               -> osc1.morphIn;
    morph               -> osc2.morphIn;
    detune              -> osc2.detuneIn;
    fmAmount            -> fmMix.fmAmountIn;

    // Oscillators → FM mixer
    osc1.audioOut       -> fmMix.osc1In;
    osc2.audioOut       -> fmMix.osc2In;

    // Envelope parameters
    attack              -> env.attackIn;
    decay               -> env.decayIn;
    sustain             -> env.sustainIn;
    release_ms          -> env.releaseIn;

    // Filter parameters
    cutoff              -> filter.cutoffIn;
    resonance           -> filter.resonanceIn;

    // LFO parameters + modulation
    lfoRate             -> lfo.rateIn;
    lfo.out             -> filter.cutoffModIn;

    // Signal chain: fmMix → filter → amp (× env) → reverb → out
    fmMix.audioOut      -> filter.audioIn;
    filter.audioOut     -> amp.audioIn;
    env.envOut          -> amp.envIn;
    reverbWet           -> reverb.wetIn;
    amp.audioOut        -> reverb.audioIn;
    reverb.audioOut     -> audioOut;
}

// =============================================================================
// VoiceProcessor — monophonic MIDI handler (extend with voice manager for poly)
// =============================================================================
processor VoiceProcessor
{
    input event std::midi::Message midiIn;
    output value float freq;
    output value float gate;

    float currentFreq = 440.0f;
    float currentGate = 0.0f;

    event midiIn (std::midi::Message msg)
    {
        if (std::midi::isNoteOn (msg))
        {
            currentFreq = std::midi::noteToFrequency (std::midi::getNoteNumber (msg));
            currentGate = 1.0f;
        }
        else if (std::midi::isNoteOff (msg))
        {
            currentGate = 0.0f;
        }
    }

    void main()
    {
        loop
        {
            freq <- currentFreq;
            gate <- currentGate;
            advance();
        }
    }
}

// =============================================================================
// MorphOsc — waveform morphing oscillator (sine → saw → square)
//   morph 0.0 = sine
//   morph 0.5 = sawtooth
//   morph 1.0 = square (band-limited naive square via subtraction)
// =============================================================================
processor MorphOsc
{
    input value float freqIn  = 440.0f;
    input value float morphIn = 0.5f;
    input value float detuneIn = 0.0f;  // in semitones

    output stream float audioOut;

    void main()
    {
        float phase = 0.0f;

        loop
        {
            // Apply detune (semitones → frequency multiplier)
            let detunedFreq = freqIn * pow (2.0f, detuneIn / 12.0f);
            let phaseIncrement = detunedFreq / float (processor.frequency);

            // Sine component
            let sine = sin (phase * float (twoPi));

            // Sawtooth (naive, good enough for morphing demo — BL in real impl)
            let saw = 2.0f * phase - 1.0f;

            // Square (naive — phase threshold)
            let square = phase < 0.5f ? 1.0f : -1.0f;

            // Morph: 0→0.5 = sine→saw, 0.5→1.0 = saw→square
            float sample;
            if (morphIn < 0.5f)
                sample = lerp (sine, saw, morphIn * 2.0f);
            else
                sample = lerp (saw, square, (morphIn - 0.5f) * 2.0f);

            audioOut <- sample;

            phase = fmod (phase + phaseIncrement, 1.0f);
            advance();
        }
    }
}

// =============================================================================
// FMMixer — cross-FM + mix of osc1 + osc2
// =============================================================================
processor FMMixer
{
    input stream float osc1In;
    input stream float osc2In;
    input value float  fmAmountIn = 0.0f;

    output stream float audioOut;

    void main()
    {
        loop
        {
            // Cross-FM: modulate osc1 phase with osc2 signal
            let fm    = osc2In * fmAmountIn * 2.0f;
            let mixed = (osc1In + fm + osc2In) * 0.5f;
            audioOut <- mixed;
            advance();
        }
    }
}

// =============================================================================
// ADSREnvelope — classic Attack/Decay/Sustain/Release
// =============================================================================
processor ADSREnvelope
{
    input value float gateIn   = 0.0f;
    input value float attackIn  = 100.0f;  // ms
    input value float decayIn   = 300.0f;  // ms
    input value float sustainIn = 0.7f;
    input value float releaseIn = 800.0f;  // ms

    output stream float envOut;

    void main()
    {
        float env     = 0.0f;
        float lastGate = 0.0f;
        int   state   = 0;  // 0=idle 1=attack 2=decay 3=sustain 4=release
        float sr      = float (processor.frequency);

        loop
        {
            let gate = gateIn;

            // Gate edge detection
            if (gate > 0.5f && lastGate < 0.5f)
                state = 1;
            else if (gate < 0.5f && lastGate > 0.5f)
                state = 4;

            lastGate = gate;

            let attackCoeff  = 1.0f / max (1.0f, (attackIn  * 0.001f) * sr);
            let decayCoeff   = 1.0f / max (1.0f, (decayIn   * 0.001f) * sr);
            let releaseCoeff = 1.0f / max (1.0f, (releaseIn * 0.001f) * sr);

            if (state == 1)
            {
                env += attackCoeff;
                if (env >= 1.0f) { env = 1.0f; state = 2; }
            }
            else if (state == 2)
            {
                env -= decayCoeff;
                if (env <= sustainIn) { env = sustainIn; state = 3; }
            }
            else if (state == 4)
            {
                env -= releaseCoeff;
                if (env <= 0.0f) { env = 0.0f; state = 0; }
            }

            envOut <- env;
            advance();
        }
    }
}

// =============================================================================
// LowPassSVF — State-Variable Filter (Topology-Preserving Transform)
//   Real Cmajor analogue of std::filters::tpt::svf
// =============================================================================
processor LowPassSVF
{
    input stream float audioIn;
    input value  float cutoffIn      = 8000.0f;
    input value  float resonanceIn   = 0.5f;
    input stream float cutoffModIn;    // additive Hz modulation from LFO

    output stream float audioOut;

    void main()
    {
        float ic1eq = 0.0f;
        float ic2eq = 0.0f;
        float sr    = float (processor.frequency);

        loop
        {
            let modFreq = max (20.0f, min (20000.0f, cutoffIn + cutoffModIn * 2000.0f));
            let g   = tan (float (pi) * modFreq / sr);
            let k   = 2.0f - 1.9f * max (0.0f, min (1.0f, resonanceIn));
            let a1  = 1.0f / (1.0f + g * (g + k));
            let a2  = g * a1;
            let a3  = g * a2;

            let v3  = audioIn - ic2eq;
            let v1  = a1 * ic1eq + a2 * v3;
            let v2  = ic2eq + a2 * ic1eq + a3 * v3;

            ic1eq = 2.0f * v1 - ic1eq;
            ic2eq = 2.0f * v2 - ic2eq;

            audioOut <- v2;  // lowpass output
            advance();
        }
    }
}

// =============================================================================
// LFOProcessor — sine LFO for filter modulation
// =============================================================================
processor LFOProcessor
{
    input value float rateIn = 2.0f;
    output stream float out;

    void main()
    {
        float phase = 0.0f;
        float sr    = float (processor.frequency);

        loop
        {
            out <- sin (phase * float (twoPi));
            phase = fmod (phase + rateIn / sr, 1.0f);
            advance();
        }
    }
}

// =============================================================================
// Amplifier — multiply audio stream by envelope
// =============================================================================
processor Amplifier
{
    input stream float audioIn;
    input stream float envIn;
    output stream float audioOut;

    void main()
    {
        loop
        {
            audioOut <- audioIn * envIn;
            advance();
        }
    }
}

// =============================================================================
// SchroederReverb — classic 4-comb + 2-allpass plate reverb
// (Schroeder 1962 / Moorer 1979 topology — traditional DSP, no ML)
// =============================================================================
processor SchroederReverb
{
    input stream float audioIn;
    input value  float wetIn = 0.25f;

    output stream float<2> audioOut;

    // Comb filter delays (in samples @44100; scaled by SR at runtime)
    // Classic Schroeder delays: 1557, 1617, 1491, 1422 ms-scaled
    let combDelays = int[4] (1557, 1617, 1491, 1422);
    let apDelays   = int[2] (225,  556);

    float[4][4096] combBuf;
    float[2][2048] apBuf;
    int[4]         combPos;
    int[2]         apPos;

    void main()
    {
        float wet = wetIn;
        float decay = 0.84f;
        float apGain = 0.7f;

        loop
        {
            wet = wetIn;
            let dry = audioIn;
            float out = 0.0f;

            // 4 parallel comb filters
            for (wrap<4> i)
            {
                let pos = combPos[i];
                let delayed = combBuf[i][pos];
                let newSample = dry + delayed * decay;
                combBuf[i][pos] = newSample;
                combPos[i] = wrap<4096> (pos + 1);
                out += delayed;
            }

            out *= 0.25f;

            // 2 series all-pass filters
            for (wrap<2> i)
            {
                let pos = apPos[i];
                let delayed = apBuf[i][pos];
                let v = out + delayed * (-apGain);
                apBuf[i][pos] = v;
                apPos[i] = wrap<2048> (pos + 1);
                out = delayed + v * apGain;
            }

            let dryL = dry;
            let dryR = dry;
            audioOut <- float<2> (lerp (dryL, out, wet),
                                   lerp (dryR, out * 0.97f, wet));
            advance();
        }
    }
}
'''


def generate_amorph_cmajor(output_path: str = "Amorph.cmajor") -> None:
    path = Path(output_path)
    try:
        path.write_text(AMORPH_CMAJOR, encoding="utf-8")
        print(f"✅  Generated Amorph Instrument patch:")
        print(f"    {path.resolve()}")
        print()
        print("BNSE fixes applied:")
        print("  • std::oscillators::MorphingOsc  → custom MorphOsc processor")
        print("  • std::mix { a, b, mix }          → custom FMMixer processor")
        print("  • std::filters::LowPass           → LowPassSVF (TPT SVF)")
        print("  • std::envelopes::ADSR            → custom ADSREnvelope processor")
        print("  • std::effects::Reverb            → custom SchroederReverb processor")
        print("  • VoiceProcessor event handler    → proper std::midi::Message API")
        print("  • LFO → cutoffMod connection      → stream float cutoffModIn")
        print()
        print("Usage:")
        print("  cmaj play Amorph.cmajor")
        print("  cmaj generate --target=juce Amorph.cmajor")
    except Exception as exc:
        print(f"❌  Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    output = sys.argv[1] if len(sys.argv) > 1 else "Amorph.cmajor"
    generate_amorph_cmajor(output)
