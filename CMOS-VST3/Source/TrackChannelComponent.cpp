// Source/TrackChannelComponent.cpp
#include "TrackChannelComponent.h"

TrackChannelComponent::TrackChannelComponent(const juce::String& name, juce::Colour colour)
    : trackName(name), trackColour(colour)
{
    // Fader (vertical)
    fader.setSliderStyle(juce::Slider::LinearVertical);
    fader.setTextBoxStyle(juce::Slider::NoTextBox, true, 0, 0);
    fader.setRange(0.0, 100.0, 1.0);
    fader.setValue(75.0);
    fader.addListener(this);
    addAndMakeVisible(fader);

    // Pan (horizontal)
    pan.setSliderStyle(juce::Slider::LinearHorizontal);
    pan.setTextBoxStyle(juce::Slider::NoTextBox, true, 0, 0);
    pan.setRange(-64.0, 64.0, 1.0);
    pan.setValue(0.0);
    addAndMakeVisible(pan);

    // dB label
    dbLabel.setText("-3.0", juce::dontSendNotification);
    dbLabel.setFont(juce::Font("Menlo", 9.0f, juce::Font::plain));
    dbLabel.setJustificationType(juce::Justification::centred);
    addAndMakeVisible(dbLabel);

    // Example module buttons (visual only, toggle on click)
    const juce::String mods[] = {"EQ", "COMP", "SAT", "GATE", "DE-S", "PLATE"};
    for (const auto& m : mods)
    {
        auto* btn = new juce::TextButton(m);
        btn->setClickingTogglesState(true);
        btn->setToggleState(true, juce::dontSendNotification);
        btn->setColour(juce::TextButton::buttonColourId, juce::Colours::transparentBlack);
        btn->setColour(juce::TextButton::buttonOnColourId, juce::Colour(0xFFBA7517));
        btn->setColour(juce::TextButton::textColourOnId, juce::Colour(0xFFBA7517));
        btn->setColour(juce::TextButton::textColourOffId, juce::Colour(0xFF888780));
        addAndMakeVisible(btn);
        moduleButtons.add(btn);
    }
}

void TrackChannelComponent::paint(juce::Graphics& g)
{
    auto bounds = getLocalBounds().toFloat();

    // Background (turns warning color in Stank Mode)
    g.fillAll(stankMode ? juce::Colour(0xFFFAEEDA) : juce::Colours::white);

    // Track name (colored)
    g.setColour(trackColour);
    g.setFont(juce::Font("Menlo", 9.0f, juce::Font::bold));
    g.drawText(trackName, bounds.removeFromTop(18.0f).reduced(4.0f), juce::Justification::centred, false);

    // Dual VU meters (L/R side-by-side)
    auto vuArea = bounds.removeFromTop(68.0f).reduced(8.0f, 4.0f);
    const float barW = 18.0f;
    const float gap = 4.0f;

    // Left VU
    auto leftVU = vuArea.removeFromLeft(barW);
    g.setColour(juce::Colour(0xFF242422));
    g.fillRect(leftVU);
    g.setColour(juce::Colour(0xFF639922));
    g.fillRect(leftVU.removeFromBottom(vuLevel * leftVU.getHeight()));

    // Right VU
    auto rightVU = vuArea.removeFromRight(barW);
    g.setColour(juce::Colour(0xFF242422));
    g.fillRect(rightVU);
    g.setColour(juce::Colour(0xFF639922));
    g.fillRect(rightVU.removeFromBottom(vuLevel * rightVU.getHeight()));

    // Gain Reduction bar
    auto grArea = bounds.removeFromTop(5.0f).reduced(8.0f, 0.0f);
    g.setColour(juce::Colour(0xFF242422));
    g.fillRect(grArea);
    g.setColour(juce::Colour(0xFF185FA5));
    g.fillRect(grArea.withWidth(grArea.getWidth() * vuGR));

    // Module buttons area (already added as children)
}

void TrackChannelComponent::resized()
{
    auto area = getLocalBounds();

    area.removeFromTop(20); // name

    // VU area is painted, not child

    area.removeFromTop(78); // VU + GR

    // Fader
    fader.setBounds(area.removeFromTop(80).reduced(12, 4));

    // dB label
    dbLabel.setBounds(area.removeFromTop(18).reduced(8, 0));

    // Pan
    pan.setBounds(area.removeFromTop(24).reduced(8, 0));

    // Module buttons (horizontal wrap)
    auto modsArea = area.reduced(4);
    int x = modsArea.getX();
    int y = modsArea.getY();
    for (auto* btn : moduleButtons)
    {
        btn->setBounds(x, y, 34, 14);
        x += 38;
        if (x > modsArea.getRight() - 34)
        {
            x = modsArea.getX();
            y += 18;
        }
    }
}

void TrackChannelComponent::sliderValueChanged(juce::Slider* slider)
{
    if (slider == &fader)
    {
        const float db = (fader.getValue() / 100.0f * 40.0f) - 32.0f;
        dbLabel.setText((db >= 0.0f ? "+" : "") + juce::String(db, 1), juce::dontSendNotification);
    }
    repaint();
}

void TrackChannelComponent::updateMeters(float level, float gr)
{
    vuLevel = juce::jlimit(0.0f, 1.0f, level);
    vuGR = juce::jlimit(0.0f, 1.0f, gr);
    repaint();
}

void TrackChannelComponent::setStankMode(bool on)
{
    stankMode = on;
    repaint();
}
