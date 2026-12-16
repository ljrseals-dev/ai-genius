// Source/MotifAutomixPluginEditor.h
#pragma once

#include <JuceHeader.h>
#include "MotifAutomixPluginProcessor.h"

// Forward declarations for all custom components
class TrackChannelComponent;
class MasterMeterComponent;
class SpectrumComponent;
class GoniometerComponent;
class SectionTimelineComponent;

class MotifAutomixPluginEditor final : public juce::AudioProcessorEditor,
                                       public juce::Timer,
                                       public juce::ComboBox::Listener
{
public:
    explicit MotifAutomixPluginEditor(MotifAutomixPluginProcessor& processor);
    ~MotifAutomixPluginEditor() override;

    void paint(juce::Graphics& g) override;
    void resized() override;
    void timerCallback() override;

    void comboBoxChanged(juce::ComboBox* comboBoxThatHasChanged) override;

private:
    MotifAutomixPluginProcessor& processor;

    // Header section (NeXT/Apple minimal style)
    juce::Label logoLabel;
    juce::ComboBox presetCombo;
    juce::TextButton analyzeBtn{"ANALYZE"};
    juce::TextButton mixBtn{"MIX"};
    juce::TextButton stankBtn{"STANK MODE"};

    // Track channels container
    juce::Viewport trackViewport;
    juce::Component trackContainer;
    juce::OwnedArray<TrackChannelComponent> trackChannels;

    // Master meter
    std::unique_ptr<MasterMeterComponent> masterMeter;

    // Analysis visuals
    std::unique_ptr<SpectrumComponent> spectrum;
    std::unique_ptr<GoniometerComponent> gonio;
    juce::Component statsPanel;

    // Section timeline
    std::unique_ptr<SectionTimelineComponent> timeline;

    // Live animation state (mirrors HTML demo exactly)
    float phase = 0.0f;
    bool stankMode = false;
    juce::Array<float> trackLevels;
    juce::Array<float> trackGR;

    void buildTrackChannels();
    void buildStatsPanel();
    void updateStankModeUI();

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(MotifAutomixPluginEditor)
};
