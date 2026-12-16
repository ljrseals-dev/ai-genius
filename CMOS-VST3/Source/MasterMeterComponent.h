// Source/MasterMeterComponent.h
#pragma once

#include <JuceHeader.h>

/**
 * MasterMeterComponent — Exact visual replica of the HTML demo master section
 * Vertical stereo VU, Integrated/SHORT/MOM LUFS values, True Peak bar + value,
 * Limiter GR bar + dB readout.
 * Matches the HTML master meter layout and live updates 1:1.
 */
class MasterMeterComponent final : public juce::Component
{
public:
    MasterMeterComponent();

    /** Called every frame from Editor::timerCallback() */
    void updateMeters(float leftLevel, float rightLevel, bool isStankMode);

    void paint(juce::Graphics& g) override;
    void resized() override;

private:
    float masterL = 0.62f;
    float masterR = 0.62f;
    bool stankMode = false;

    // Live values (mirrors HTML)
    float intLUFS = -14.2f;
    float shortLUFS = -13.8f;
    float momLUFS = -12.1f;
    float truePeak = -1.2f;
    float limiterGR = 0.0f;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(MasterMeterComponent)
};
