// Source/MotifAutomixPluginProcessor.h
#pragma once

#include <JuceHeader.h>
#include "DSP/AutoMixEngine.h"

// =============================================================================
// MotifAutomixPluginProcessor
// VST3/AU host-facing audio processor.  All DSP lives in AutoMixEngine.
// Parameters are managed by AudioProcessorValueTreeState for full automation.
// =============================================================================

class MotifAutomixPluginProcessor final
    : public juce::AudioProcessor,
      public juce::AudioProcessorValueTreeState::Listener
{
public:
    MotifAutomixPluginProcessor();
    ~MotifAutomixPluginProcessor() override;

    // ── JUCE lifecycle ────────────────────────────────────────────────────────
    void prepareToPlay  (double sampleRate, int samplesPerBlock) override;
    void releaseResources() override;

    bool isBusesLayoutSupported (const BusesLayout& layouts) const override;

    void processBlock (juce::AudioBuffer<float>&, juce::MidiBuffer&) override;

    // ── Editor ────────────────────────────────────────────────────────────────
    juce::AudioProcessorEditor* createEditor() override;
    bool hasEditor() const override { return true; }

    // ── Plugin identity ───────────────────────────────────────────────────────
    const juce::String getName() const override { return "Motif Automix"; }

    bool acceptsMidi()  const override { return false; }
    bool producesMidi() const override { return false; }
    bool isMidiEffect() const override { return false; }

    double getTailLengthSeconds() const override { return 0.4; } // reverb tail

    // ── Programs (not used — presets handled via APVTS) ───────────────────────
    int  getNumPrograms()   override { return 1; }
    int  getCurrentProgram() override { return 0; }
    void setCurrentProgram (int)  override {}
    const juce::String getProgramName (int) override { return "Default"; }
    void changeProgramName (int, const juce::String&) override {}

    // ── State ─────────────────────────────────────────────────────────────────
    void getStateInformation (juce::MemoryBlock& destData) override;
    void setStateInformation (const void* data, int sizeInBytes) override;

    // ── Parameter listener ────────────────────────────────────────────────────
    void parameterChanged (const juce::String& parameterID, float newValue) override;

    // ── DSP engine — accessed by Editor for metering readback ─────────────────
    AutoMixEngine dspEngine;

    // ── APVTS — accessed by Editor for knob/fader attachments ─────────────────
    juce::AudioProcessorValueTreeState parameters;

private:
    // Serialised lock for Editor ↔ processBlock thread safety
    juce::CriticalSection lock;

    // Push all current APVTS values to DSP engine
    void applyCurrentParameters();

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (MotifAutomixPluginProcessor)
};
