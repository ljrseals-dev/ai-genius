// Source/GoniometerComponent.h
#pragma once

#include <JuceHeader.h>

/**
 * GoniometerComponent — Exact visual replica of the HTML demo goniometer
 * 112×100 canvas, M/S crosshair grid, 7 animated correlation dots,
 * Stank Mode red/high-alpha dots vs normal green.
 * Matches the JavaScript drawGonio() function 1:1.
 */
class GoniometerComponent final : public juce::Component
{
public:
    GoniometerComponent();

    /** Called every frame from Editor::timerCallback() */
    void setStankMode(bool isStank) noexcept;

    void paint(juce::Graphics& g) override;
    void resized() override;

private:
    bool stankMode = false;

    // Pre-allocated random values for deterministic animation feel
    juce::Random rng;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(GoniometerComponent)
};
