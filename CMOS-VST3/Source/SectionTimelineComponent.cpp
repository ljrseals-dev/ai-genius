// Source/SectionTimelineComponent.cpp
#include "SectionTimelineComponent.h"

SectionTimelineComponent::SectionTimelineComponent()
{
    // Exact same sections + colors as the HTML demo (SC object)
    sections = {
        {"INTRO",    "1–8",   juce::Colour(0xFFE6F1FB), juce::Colour(0xFF185FA5)},
        {"VERSE 1",  "9–24",  juce::Colour(0xFFEAF3DE), juce::Colour(0xFF3B6D11)},
        {"PRE-CH",   "25–32", juce::Colour(0xFFFAEEDA), juce::Colour(0xFF854F0B)},
        {"CHORUS 1", "33–48", juce::Colour(0xFFFCEBEB), juce::Colour(0xFFA32D2D)},
        {"VERSE 2",  "49–64", juce::Colour(0xFFEAF3DE), juce::Colour(0xFF3B6D11)},
        {"CHORUS 2", "65–80", juce::Colour(0xFFFCEBEB), juce::Colour(0xFFA32D2D)},
        {"BRIDGE",   "81–88", juce::Colour(0xFFEEEDFE), juce::Colour(0xFF533AB7)},
        {"OUTRO",    "89–96", juce::Colour(0xFFF1EFE8), juce::Colour(0xFF5F5E5A)}
    };

    addMouseListener(this, true);
    setOpaque(true);
}

void SectionTimelineComponent::setActiveSection(int index) noexcept
{
    if (index < 0 || index >= sections.size()) return;
    activeIndex = index;
    repaint();
}

void SectionTimelineComponent::paint(juce::Graphics& g)
{
    const auto bounds = getLocalBounds().toFloat();
    const float H = bounds.getHeight();

    // Left "Sections" label (exact HTML style)
    g.setColour(juce::Colour(0xFF888780));
    g.setFont(juce::Font("Menlo", 8.0f, juce::Font::plain));
    g.drawText("Sections", juce::Rectangle<float>(6.0f, 0.0f, 60.0f, H),
               juce::Justification::centredLeft, false);

    // Draw each section pill
    for (int i = 0; i < sections.size(); ++i)
    {
        const auto& sec = sections[i];
        const auto r = pillBounds[i];

        // Background
        g.setColour(sec.bgColour);
        g.fillRoundedRectangle(r, 4.0f);

        // Border
        g.setColour(sec.fgColour.withAlpha(0.55f));
        g.drawRoundedRectangle(r, 4.0f, 0.5f);

        // Active outline
        if (i == activeIndex)
        {
            g.setColour(sec.fgColour);
            g.drawRoundedRectangle(r.expanded(1.0f), 4.0f, 1.5f);
        }

        // Text
        g.setColour(sec.fgColour);
        g.setFont(juce::Font("Menlo", 9.0f, juce::Font::plain));

        const juce::String displayText = sec.label + "  " + sec.barRange;
        g.drawText(displayText, r.reduced(2.0f), juce::Justification::centred, false);
    }
}

void SectionTimelineComponent::resized()
{
    const auto area = getLocalBounds().toFloat().withTrimmedLeft(68.0f); // space for label
    const int numSections = sections.size();
    const float padding = 4.0f;
    const float totalWidth = area.getWidth() - padding * (numSections - 1);
    const float pillWidth = totalWidth / static_cast<float>(numSections);

    pillBounds.clear();
    float x = area.getX();

    for (int i = 0; i < numSections; ++i)
    {
        const float w = (i == numSections - 1) ? pillWidth + 2.0f : pillWidth; // last pill gets any rounding remainder
        pillBounds.add(juce::Rectangle<float>(x, 2.0f, w, area.getHeight() - 4.0f));
        x += pillWidth + padding;
    }
}

void SectionTimelineComponent::mouseDown(const juce::MouseEvent& e)
{
    for (int i = 0; i < pillBounds.size(); ++i)
    {
        if (pillBounds[i].contains(e.getPosition().toFloat()))
        {
            setActiveSection(i);
            return;
        }
    }
}
