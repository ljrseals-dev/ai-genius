// Source/MasterMeterComponent.cpp
#include "MasterMeterComponent.h"

MasterMeterComponent::MasterMeterComponent()
{
    setOpaque(true);
}

void MasterMeterComponent::updateMeters(float leftLevel, float rightLevel, bool isStankMode)
{
    masterL = juce::jlimit(0.0f, 1.0f, leftLevel);
    masterR = juce::jlimit(0.0f, 1.0f, rightLevel);
    stankMode = isStankMode;

    // Simulate live LUFS / TP / GR movement (exact same ranges as HTML demo)
    intLUFS  = -14.2f + (juce::Random::getSystemRandom().nextFloat() * 0.8f - 0.4f);
    shortLUFS = -13.8f + (juce::Random::getSystemRandom().nextFloat() * 0.6f - 0.3f);
    momLUFS  = -12.1f + (juce::Random::getSystemRandom().nextFloat() * 0.76f - 0.38f);
    truePeak = -1.2f + (juce::Random::getSystemRandom().nextFloat() * 0.6f - 0.3f);
    limiterGR = juce::jmax(0.0f, (masterL - 0.91f) * 9.0f);

    repaint();
}

void MasterMeterComponent::paint(juce::Graphics& g)
{
    const auto bounds = getLocalBounds().toFloat();
    const float W = bounds.getWidth();
    const float H = bounds.getHeight();

    // Background
    g.fillAll(juce::Colour(0xFF242422)); // secondary background (dark mode friendly)

    // "MASTER" label
    g.setColour(juce::Colour(0xFF888780));
    g.setFont(juce::Font("Menlo", 9.0f, juce::Font::plain));
    g.drawText("MASTER", juce::Rectangle<float>(4.0f, 4.0f, W - 8.0f, 14.0f), juce::Justification::centred, false);

    // Stereo VU (two vertical bars side-by-side)
    auto vuArea = bounds.withTrimmedTop(28.0f).withTrimmedBottom(140.0f).reduced(12.0f, 0.0f);
    const float vuHeight = vuArea.getHeight();
    const float vuWidth = 26.0f;

    // Left VU
    g.setColour(juce::Colour(0xFF639922));
    g.fillRect(vuArea.withWidth(vuWidth).removeFromBottom(masterL * vuHeight));

    // Right VU
    g.setColour(juce::Colour(0xFF639922));
    g.fillRect(vuArea.withX(vuArea.getX() + vuWidth + 8.0f).withWidth(vuWidth).removeFromBottom(masterR * vuHeight));

    // LUFS rows (INT, SHT, MOM)
    auto lufsY = vuArea.getBottom() + 12.0f;
    auto row = [&](const juce::String& label, float value)
    {
        g.setColour(juce::Colour(0xFF888780));
        g.setFont(juce::Font("Menlo", 8.0f, juce::Font::plain));
        g.drawText(label, juce::Rectangle<float>(8.0f, lufsY, 24.0f, 14.0f), juce::Justification::left, false);

        g.setColour(juce::Colours::white);
        g.setFont(juce::Font("Menlo", 12.0f, juce::Font::bold));
        g.drawText(juce::String(value, 1), juce::Rectangle<float>(36.0f, lufsY, 40.0f, 14.0f), juce::Justification::right, false);

        g.setColour(juce::Colour(0xFF888780));
        g.drawText("LU", juce::Rectangle<float>(80.0f, lufsY, 20.0f, 14.0f), juce::Justification::left, false);

        lufsY += 18.0f;
    };

    row("INT", intLUFS);
    row("SHT", shortLUFS);
    row("MOM", momLUFS);

    // True Peak section
    lufsY += 8.0f;
    g.setColour(juce::Colour(0xFF888780));
    g.setFont(juce::Font("Menlo", 8.0f, juce::Font::plain));
    g.drawText("True Peak", juce::Rectangle<float>(8.0f, lufsY, 80.0f, 14.0f), juce::Justification::left, false);

    // TP bar
    const float tpPct = juce::jlimit(0.0f, 1.0f, (truePeak + 20.0f) / 20.0f);
    auto tpBar = juce::Rectangle<float>(8.0f, lufsY + 18.0f, 72.0f, 5.0f);
    g.setColour(juce::Colour(0xFF242422));
    g.fillRect(tpBar);
    g.setColour(tpPct > 0.95f ? juce::Colour(0xFFE24B4A)
               : tpPct > 0.85f ? juce::Colour(0xFFBA7517)
                               : juce::Colour(0xFF639922));
    g.fillRect(tpBar.withWidth(tpBar.getWidth() * tpPct));

    // TP value
    g.setColour(juce::Colour(0xFF888780));
    g.drawText(juce::String(truePeak, 1), juce::Rectangle<float>(8.0f, lufsY + 26.0f, 72.0f, 12.0f),
               juce::Justification::centred, false);

    // Limiter GR
    lufsY += 48.0f;
    g.setColour(juce::Colour(0xFF888780));
    g.drawText("Lim GR", juce::Rectangle<float>(8.0f, lufsY, 72.0f, 12.0f), juce::Justification::left, false);

    auto grBar = juce::Rectangle<float>(8.0f, lufsY + 14.0f, 72.0f, 5.0f);
    g.setColour(juce::Colour(0xFF242422));
    g.fillRect(grBar);
    g.setColour(juce::Colour(0xFF185FA5));
    g.fillRect(grBar.withWidth(grBar.getWidth() * juce::jlimit(0.0f, 1.0f, limiterGR / 10.0f)));

    // GR dB value
    g.setColour(juce::Colours::white);
    g.setFont(juce::Font("Menlo", 9.0f, juce::Font::plain));
    g.drawText(juce::String(-limiterGR * 2.8f, 1) + " dB",
               juce::Rectangle<float>(8.0f, lufsY + 22.0f, 72.0f, 14.0f),
               juce::Justification::centred, false);
}

void MasterMeterComponent::resized()
{
    // Pure custom paint — no children
}
