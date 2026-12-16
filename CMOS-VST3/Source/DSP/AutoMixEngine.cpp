// Source/DSP/AutoMixEngine.cpp
// =============================================================================
// Motif Automix — DSP Engine implementation
// 100% traditional DSP (no ML/AI). Fully deterministic.
// =============================================================================

#include "AutoMixEngine.h"

AutoMixEngine::AutoMixEngine()
{
    inputGain.setGainDecibels (-18.0f);
    compressor.setThreshold (-18.0f); compressor.setRatio (4.0f);
    compressor.setAttack (8.0f);      compressor.setRelease (120.0f);
    compressor.setKnee (6.0f);
    deEsser.setThreshold (-30.0f);    deEsser.setRatio (8.0f);
    deEsser.setAttack (1.0f);         deEsser.setRelease (80.0f);
    gate.setThreshold (-45.0f);       gate.setAttack (2.0f); gate.setRelease (80.0f);
    limiter.setThreshold (-1.0f);     limiter.setRelease (80.0f);
    plateReverb.setRoomSize (0.70f);  plateReverb.setDamping (0.50f);
    plateReverb.setWetLevel (0.18f);  plateReverb.setDryLevel (1.0f);
    msWidth.setWidth (1.0f);
}

void AutoMixEngine::prepare (double sr, int maxBlock)
{
    sampleRate = sr; blockSize = maxBlock;
    juce::dsp::ProcessSpec spec { sr, static_cast<juce::uint32>(maxBlock), 2 };
    inputGain.prepare(spec);  hpf.prepare(spec);      lpf.prepare(spec);
    eqChain.prepare(spec);    gate.prepare(spec);      compressor.prepare(spec);
    deEsser.prepare(spec);    stankSat.prepare(spec);  msWidth.prepare(spec);
    plateReverb.prepare(spec); limiter.prepare(spec);
    oversampler.initProcessing(static_cast<size_t>(maxBlock));
    lufsMeter.prepare(spec);  rmsMeter.prepare(spec);

    *hpf.coefficients = *juce::dsp::IIR::Coefficients<float>::makeHighPass(sr, 28.0f, 0.707f);
    *lpf.coefficients = *juce::dsp::IIR::Coefficients<float>::makeLowPass(sr, 18500.0f, 0.707f);

    const int maxHaasSamples = static_cast<int>(sr * 0.021) + 1;
    haasBuffer.setSize(2, maxHaasSamples, false, true, false);
    haasBuffer.clear(); haasBufPos = 0;
    updateParametersFromPreset();
    reset();
}

void AutoMixEngine::process (juce::AudioBuffer<float>& buffer, juce::AudioPlayHead* playHead)
{
    if (buffer.getNumChannels() < 2 || buffer.getNumSamples() == 0) return;
    juce::ScopedNoDenormals noDenormals;

    sectionDetector.pushBlock(buffer);
    if (sectionDetector.isNewSection()) detectAndApplySectionChanges(buffer);

    auto runCtx = [&](auto& proc){
        juce::dsp::AudioBlock<float> blk(buffer);
        proc.process(juce::dsp::ProcessContextReplacing<float>(blk));
    };

    runCtx(inputGain);
    runCtx(hpf); runCtx(lpf);
    runCtx(gate); runCtx(compressor); runCtx(deEsser);
    runCtx(stankSat);
    runCtx(msWidth);
    if (haasDelayMs > 0.0f) applyHaasDelay(buffer);
    runCtx(plateReverb);

    {
        juce::dsp::AudioBlock<float> blk(buffer);
        auto over = oversampler.processSamplesUp(blk);
        limiter.process(juce::dsp::ProcessContextReplacing<float>(over));
        oversampler.processSamplesDown(blk);
    }

    {
        const juce::dsp::AudioBlock<const float> src(buffer);
        juce::dsp::AudioBlock<float> dst(buffer);
        lufsMeter.process(juce::dsp::ProcessContextNonReplacing<float>(src, dst));
        rmsMeter.process(juce::dsp::ProcessContextNonReplacing<float>(src, dst));
    }

    float tp = 0.0f;
    for (int ch = 0; ch < buffer.getNumChannels(); ++ch) {
        const float* d = buffer.getReadPointer(ch);
        for (int i = 0; i < buffer.getNumSamples(); ++i) tp = std::max(tp, std::abs(d[i]));
    }
    truePeakLevel.store(tp, std::memory_order_relaxed);
    const float rms = rmsMeter.getRMSLevel(0);
    crestFactor.store(rms > 1e-4f ? 20.0f * std::log10(tp / rms) : 14.0f, std::memory_order_relaxed);

    if (playHead) writeHostAutomation(playHead);
}

void AutoMixEngine::reset()
{
    inputGain.reset(); hpf.reset(); lpf.reset(); eqChain.reset();
    gate.reset(); compressor.reset(); deEsser.reset(); stankSat.reset();
    msWidth.reset(); plateReverb.reset(); limiter.reset(); oversampler.reset();
    lufsMeter.reset(); rmsMeter.reset();
    haasBuffer.clear(); haasBufPos = 0;
    sectionDetector = {};
    truePeakLevel.store(-60.0f, std::memory_order_relaxed);
    crestFactor.store(14.0f, std::memory_order_relaxed);
}

void AutoMixEngine::setStankMode(bool on) noexcept
{
    stankMode = on; stankSat.setStankMode(on); updateParametersFromPreset();
}

void AutoMixEngine::setPreset(const juce::String& name)
{
    currentPreset = name;
    setStankMode(name == "STANK FUNK");
}

juce::AudioProcessorValueTreeState::ParameterLayout AutoMixEngine::createParameterLayout()
{
    juce::AudioProcessorValueTreeState::ParameterLayout layout;
    using Ap = juce::AudioParameterFloat;
    using Ab = juce::AudioParameterBool;
    using Nr = juce::NormalisableRange<float>;

    layout.add(std::make_unique<Ap>("masterGain","Master Gain",  Nr(-30,12,0.1f),0.0f));
    layout.add(std::make_unique<Ap>("compThresh","Comp Thresh",  Nr(-40,0,0.1f),-18.0f));
    layout.add(std::make_unique<Ap>("compRatio", "Comp Ratio",   Nr(1,20,0.1f),4.0f));
    layout.add(std::make_unique<Ap>("compAttack","Comp Attack",  Nr(0.1f,200,0.1f,0.5f),8.0f));
    layout.add(std::make_unique<Ap>("compRelease","Comp Release",Nr(10,1000,1,0.5f),120.0f));
    layout.add(std::make_unique<Ap>("width",     "Stereo Width", Nr(0,2,0.01f),1.0f));
    layout.add(std::make_unique<Ap>("satDrive",  "Sat Drive",    Nr(0.5f,8,0.01f),1.8f));
    layout.add(std::make_unique<Ap>("hpfCutoff", "HPF Cutoff",   Nr(10,500,1,0.4f),28.0f));
    layout.add(std::make_unique<Ap>("revWet",    "Reverb Wet",   Nr(0,1,0.01f),0.18f));
    layout.add(std::make_unique<Ap>("haasMs",    "Haas Delay",   Nr(0,20,0.1f),0.0f));
    layout.add(std::make_unique<Ab>("stank",     "Stank Mode",   false));
    return layout;
}

void AutoMixEngine::updateParametersFromPreset()
{
    stankSat.setDrive(stankMode ? 4.5f : 1.8f);
    if      (currentPreset == "STANK FUNK")    { haasDelayMs=12; msWidth.setWidth(1.35f); plateReverb.setWetLevel(0.28f); compressor.setThreshold(-22); compressor.setRatio(8); compressor.setAttack(3); compressor.setRelease(55); }
    else if (currentPreset == "Clean Console") { haasDelayMs=0;  msWidth.setWidth(1.0f);  plateReverb.setWetLevel(0.12f); compressor.setThreshold(-18); compressor.setRatio(4); compressor.setAttack(8); compressor.setRelease(120);}
    else if (currentPreset == "Punchy Bus")    { haasDelayMs=0;  msWidth.setWidth(1.1f);  plateReverb.setWetLevel(0.08f); compressor.setThreshold(-16); compressor.setRatio(5); compressor.setAttack(4); compressor.setRelease(80); stankSat.setDrive(1.8f); }
    else if (currentPreset == "Warm Tape")     { haasDelayMs=0;  msWidth.setWidth(1.0f);  plateReverb.setWetLevel(0.18f); compressor.setThreshold(-20); compressor.setRatio(3.5f); compressor.setAttack(12); compressor.setRelease(160); stankSat.setDrive(2.2f); }
    else if (currentPreset == "Broadcast")     { haasDelayMs=0;  msWidth.setWidth(0.9f);  plateReverb.setWetLevel(0.04f); compressor.setThreshold(-14); compressor.setRatio(6); compressor.setAttack(2); compressor.setRelease(60); }
}

void AutoMixEngine::detectAndApplySectionChanges(const juce::AudioBuffer<float>&)
{
    ++sectionCount;
    const bool hi = (sectionCount % 2 == 0);
    gainRamp.setTarget(hi ? 1.5f : -2.0f, blockSize / 4);
    compThreshRamp.setTarget(hi ? -22.0f : -14.0f, blockSize / 4);
    stankSat.setDrive(stankMode ? (hi ? 5.5f : 3.5f) : (hi ? 2.4f : 1.6f));
}

void AutoMixEngine::applyHaasDelay(juce::AudioBuffer<float>& buffer)
{
    if (haasBuffer.getNumSamples() < 2) return;
    const int ds = juce::jlimit(1, haasBuffer.getNumSamples()-1,
                                static_cast<int>(haasDelayMs * sampleRate / 1000.0));
    auto* right = buffer.getWritePointer(1);
    auto* db    = haasBuffer.getWritePointer(1);
    const int bl = haasBuffer.getNumSamples();
    for (int i = 0; i < buffer.getNumSamples(); ++i) {
        const int rp = (haasBufPos - ds + bl) % bl;
        db[haasBufPos] = right[i];
        right[i] = db[rp] * 0.92f;
        haasBufPos = (haasBufPos + 1) % bl;
    }
}

void AutoMixEngine::writeHostAutomation(juce::AudioPlayHead*) {}

void AutoMixEngine::SectionDetector::pushBlock(const juce::AudioBuffer<float>& buf)
{
    float rms = 0.0f;
    const int nc = buf.getNumChannels();
    for (int ch = 0; ch < nc; ++ch) rms += buf.getRMSLevel(ch, 0, buf.getNumSamples());
    rms /= static_cast<float>(juce::jmax(1, nc));
    spectralFlux = std::abs(rms - lastRMS) * 0.8f + spectralFlux * 0.2f;
    noveltyBuffer[noveltyIndex] = spectralFlux;
    noveltyIndex = (noveltyIndex + 1) % kNoveltyLen;
    lastRMS = rms;
}

bool AutoMixEngine::SectionDetector::isNewSection()
{
    float avg = 0.0f;
    for (float v : noveltyBuffer) avg += v;
    avg /= static_cast<float>(kNoveltyLen);
    if (spectralFlux > avg * 2.8f) { ++sectionCount; return true; }
    return false;
}

void AutoMixEngine::StankSaturation::prepare(const juce::dsp::ProcessSpec&)
{
    hysteresisState[0] = hysteresisState[1] = 0.0f;
}

void AutoMixEngine::StankSaturation::process(const juce::dsp::ProcessContextReplacing<float>& ctx)
{
    auto& block = ctx.getOutputBlock();
    const int nCh = static_cast<int>(block.getNumChannels());
    const int nS  = static_cast<int>(block.getNumSamples());
    for (int ch = 0; ch < nCh; ++ch) {
        auto* s = block.getChannelPointer(ch);
        const int hc = juce::jlimit(0, 1, ch);
        for (int i = 0; i < nS; ++i) {
            hysteresisState[hc] = s[i] * 0.6f + hysteresisState[hc] * 0.4f;
            const float hyst = stankEnabled ? 0.12f * std::tanh(hysteresisState[hc]) : 0.0f;
            float sat = std::tanh(s[i] * drive + hyst);
            if (stankEnabled) sat += 0.18f * std::sin(s[i] * juce::MathConstants<float>::twoPi) * drive;
            s[i] = std::tanh(sat) * 0.92f;
        }
    }
}

void AutoMixEngine::StankSaturation::reset()
{
    hysteresisState[0] = hysteresisState[1] = 0.0f;
}

void AutoMixEngine::AutomationRamp::setTarget(float t, int samples) noexcept
{
    target = t; inc = (target - current) / static_cast<float>(juce::jmax(1, samples));
}

float AutoMixEngine::AutomationRamp::getNext() noexcept
{
    current += inc;
    if (std::abs(current - target) < 0.001f) current = target;
    return current;
}
