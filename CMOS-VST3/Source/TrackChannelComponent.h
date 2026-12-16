// Source/TrackChannelComponent.h
#pragma once

#include <JuceHeader.h>

/**
 * TrackChannelComponent — Exact visual replica of each track strip in the HTML demo
 * Per-track name (colored), dual VU meters (L/R), gain reduction bar,
 * vertical fader, horizontal pan slider, module buttons (EQ, COMP, etc.),
 * dB readout that updates with fader.
 * Matches the HTML buildChs() + live tick() animation 1:1.
 */
class TrackChannelComponent final : public juce::Component,
                                    public juce::Slider::Listener
{
public:
    TrackChannelComponent(const juce::String& name, juce::Colour colour);

    void paint(juce::Graphics& g) override;
    void resized() override;
    void sliderValueChanged(juce::Slider* slider) override;

    /** Called every frame from Editor::timerCallback() */
    void updateMeters(float level, float gr);

    void setStankMode(bool on);

    juce::Slider fader;   // vertical fader (0-100)
    juce::Slider pan;     // horizontal pan (-64 to 64)

private:
    juce::String trackName;
    juce::Colour trackColour;
    float vuLevel = 0.0f;     // 0.0 - 1.0
    float vuGR = 0.0f;        // 0.0 - 1.0
    bool stankMode = false;

    // Module buttons (click to toggle, visual only for demo)
    juce::Array<juce::TextButton*> moduleButtons;

    // dB label below fader
    juce::Label dbLabel;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(TrackChannelComponent)
};
