// Source/DSP/AutoMixEngine.h
#pragma once

#include <JuceHeader.h>

// =============================================================================
// AutoMixEngine — 100% traditional DSP autonomous mixing core
//
// Traditional DSP only (no ML/AI). Fully deterministic.
// Public member access is intentional — Processor reads/writes parameters
// directly rather than through an intermediate struct to avoid copies on the
// real-time thread.
// =============================================================================

class AutoMixEngine final
{
public:
    AutoMixEngine();
    ~AutoMixEngine() = default;

    // ── JUCE lifecycle ────────────────────────────────────────────────────────
    void prepare (double sampleRate, int maximumExpectedSamplesPerBlock);
    void process (juce::AudioBuffer<float>& buffer,
                  juce::AudioPlayHead* playHead = nullptr);
    void reset();

    // ── Motif controls ────────────────────────────────────────────────────────
    void setStankMode (bool shouldBeStank) noexcept;
    void setPreset    (const juce::String& presetName);

    bool getStankMode()        const noexcept { return stankMode; }
    int  getDetectedSections() const noexcept { return sectionCount; }

    // ── Metering (lock-free reads for Editor) ─────────────────────────────────
    float getIntegratedLUFS() const noexcept { return lufsMeter.getRMSLevel (0); }
    float getTruePeak()       const noexcept { return truePeakLevel.load(); }
    float getCrestFactor()    const noexcept { return crestFactor.load(); }

    // ── Parameter layout (called by Processor constructor) ───────────────────
    juce::AudioProcessorValueTreeState::ParameterLayout createParameterLayout();

    // ── Public DSP nodes (Processor writes params directly, zero-copy) ────────
    juce::dsp::Gain<float>      inputGain;
    juce::dsp::Compressor<float> compressor;
    juce::dsp::Width<float>     msWidth;

private:
    // ── Core state ────────────────────────────────────────────────────────────
    double sampleRate = 44100.0;
    int    blockSize  = 512;
    bool   stankMode  = false;
    juce::String currentPreset { "Clean Console" };
    int    sectionCount = 0;

    // ── Filters ───────────────────────────────────────────────────────────────
    juce::dsp::IIR::Filter<float> hpf;
    juce::dsp::IIR::Filter<float> lpf;
    juce::dsp::ProcessorChain<
        juce::dsp::IIR::Filter<float>,
        juce::dsp::IIR::Filter<float>> eqChain;

    // ── Dynamics ──────────────────────────────────────────────────────────────
    juce::dsp::Gate<float>       gate;
    juce::dsp::Compressor<float> deEsser;

    // ── Stank saturation (custom traditional DSP) ─────────────────────────────
    class StankSaturation final : public juce::dsp::ProcessorBase
    {
    public:
        void prepare (const juce::dsp::ProcessSpec& spec) override;
        void process (const juce::dsp::ProcessContextReplacing<float>& ctx) override;
        void reset()  override;
        void setDrive     (float d) noexcept { drive = d; }
        void setStankMode (bool  on) noexcept { stankEnabled = on; }
    private:
        float drive = 1.0f;
        bool  stankEnabled = false;
        float hysteresisState[2] { 0.0f, 0.0f };
    } stankSat;

    // ── Spatial ───────────────────────────────────────────────────────────────
    juce::dsp::Reverb<float> plateReverb;
    float haasDelayMs = 0.0f;
    // Simple Haas delay line (max 20 ms @ 192 kHz = 3840 samples)
    juce::AudioBuffer<float> haasBuffer;
    int haasBufPos = 0;

    // ── Limiter + oversampler ─────────────────────────────────────────────────
    juce::dsp::Limiter<float> limiter;
    juce::dsp::Oversampling<float> oversampler {
        2,  // 2 channels
        2,  // 2^2 = 4× oversampling
        juce::dsp::Oversampling<float>::filterHalfBandPolyphaseIIR,
        true  // interleavedProcessing = true → more cache-friendly
    };

    // ── Metering (atomic for lock-free read from Editor thread) ───────────────
    juce::dsp::LevelMeter<float> lufsMeter;
    juce::dsp::LevelMeter<float> rmsMeter;
    std::atomic<float> truePeakLevel { -60.0f };
    std::atomic<float> crestFactor   { 14.0f };

    // ── Section detection ─────────────────────────────────────────────────────
    struct SectionDetector
    {
        static constexpr int kNoveltyLen = 128;
        float noveltyBuffer[kNoveltyLen] {};
        int   noveltyIndex = 0;
        float lastRMS      = 0.0f;
        float spectralFlux = 0.0f;
        void pushBlock (const juce::AudioBuffer<float>& buf);
        bool isNewSection();
    } sectionDetector;

    // ── Automation smoothing ramps ─────────────────────────────────────────────
    struct AutomationRamp
    {
        float target  = 0.0f;
        float current = 0.0f;
        float inc     = 0.0f;
        void  setTarget (float t, int samples) noexcept;
        float getNext()  noexcept;
    };
    AutomationRamp gainRamp, compThreshRamp, widthRamp;

    // ── Private helpers ────────────────────────────────────────────────────────
    void updateParametersFromPreset();
    void detectAndApplySectionChanges (const juce::AudioBuffer<float>& buffer);
    void writeHostAutomation (juce::AudioPlayHead* playHead);
    void applyHaasDelay (juce::AudioBuffer<float>& buffer);

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (AutoMixEngine)
};
