// Source/SpectrumComponent.h
#pragma once

#include <JuceHeader.h>

/**
 * SpectrumComponent — Exact visual replica of the HTML demo spectrum
 * 80 bars, 20 Hz – 20 kHz, pink-noise simulation, live smoothing,
 * Stank Mode color shift, background grid + frequency labels.
 * Matches the JavaScript drawSpec() function 1:1.
 */
class SpectrumComponent final : public juce::Component
{
public:
    SpectrumComponent();

    /** Called every frame from Editor::timerCallback() */
    void updateData(const juce::Array<float>& newData, bool isStankMode);

    void paint(juce::Graphics& g) override;
    void resized() override;

private:
    juce::Array<float> spectrumData;   // smoothed values (0.0 – 1.0)
    juce::Array<float> rawData;        // raw values for peak dots
    bool stankMode = false;

    // Pre-calculated log frequency positions (matches HTML Math.pow)
    std::array<float, 80> freqPositions;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(SpectrumComponent)
};
