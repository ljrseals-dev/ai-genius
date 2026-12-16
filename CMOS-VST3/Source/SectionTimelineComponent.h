// Source/SectionTimelineComponent.h
#pragma once

#include <JuceHeader.h>

/**
 * SectionTimelineComponent — Exact visual replica of the HTML demo timeline
 * Horizontal colored section pills (INTRO, VERSE 1, …), active highlight outline,
 * exact colors from HTML SC object, mouse-click to change active section.
 * Matches the JavaScript buildTL() + section click handler 1:1.
 */
class SectionTimelineComponent final : public juce::Component,
                                       public juce::MouseListener
{
public:
    SectionTimelineComponent();

    /** Called from Editor when a new section is detected or user clicks */
    void setActiveSection(int index) noexcept;

    int getActiveSection() const noexcept { return activeIndex; }

    void paint(juce::Graphics& g) override;
    void resized() override;
    void mouseDown(const juce::MouseEvent& e) override;

private:
    struct Section
    {
        juce::String label;
        juce::String barRange;
        juce::Colour bgColour;
        juce::Colour fgColour;
    };

    juce::Array<Section> sections;
    int activeIndex = 3; // matches HTML activeSec = 3 (CHORUS 1)

    // Pre-computed bounds for each pill (updated in resized())
    juce::Array<juce::Rectangle<float>> pillBounds;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(SectionTimelineComponent)
};// Source/SectionTimelineComponent.h
#pragma once

#include <JuceHeader.h>

/**
 * SectionTimelineComponent — Exact visual replica of the HTML demo timeline
 * Horizontal colored section pills (INTRO, VERSE 1, …), active highlight outline,
 * exact colors from HTML SC object, mouse-click to change active section.
 * Matches the JavaScript buildTL() + section click handler 1:1.
 */
class SectionTimelineComponent final : public juce::Component,
                                       public juce::MouseListener
{
public:
    SectionTimelineComponent();

    /** Called from Editor when a new section is detected or user clicks */
    void setActiveSection(int index) noexcept;

    int getActiveSection() const noexcept { return activeIndex; }

    void paint(juce::Graphics& g) override;
    void resized() override;
    void mouseDown(const juce::MouseEvent& e) override;

private:
    struct Section
    {
        juce::String label;
        juce::String barRange;
        juce::Colour bgColour;
        juce::Colour fgColour;
    };

    juce::Array<Section> sections;
    int activeIndex = 3; // matches HTML activeSec = 3 (CHORUS 1)

    // Pre-computed bounds for each pill (updated in resized())
    juce::Array<juce::Rectangle<float>> pillBounds;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(SectionTimelineComponent)
};
