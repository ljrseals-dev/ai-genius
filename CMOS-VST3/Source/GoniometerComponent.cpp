// Source/GoniometerComponent.cpp
#include "GoniometerComponent.h"

GoniometerComponent::GoniometerComponent()
{
    setOpaque(true);
    rng.setSeed(0xDEADBEEF); // reproducible animation
}

void GoniometerComponent::setStankMode(bool isStank) noexcept
{
    stankMode = isStank;
    repaint();
}

void GoniometerComponent::paint(juce::Graphics& g)
{
    const auto bounds = getLocalBounds().toFloat();
    const float W = bounds.getWidth();
    const float H = bounds.getHeight();
    const float cx2 = W * 0.5f;
    const float cy = H * 0.5f;

    // Background (exact match to HTML dark/light mode)
    g.fillAll(juce::Colour(0xFFEBE9E4)); // light mode default
    if (juce::Desktop::getInstance().isDarkModeActive())
        g.fillAll(juce::Colour(0xFF161616).withAlpha(0.13f));

    // Grid lines (horizontal, vertical, both diagonals)
    g.setColour(juce::Colours::black.withAlpha(0.07f));
    g.setStrokeThickness(0.5f);

    // Vertical + horizontal center
    g.drawLine(cx2, 0.0f, cx2, H);
    g.drawLine(0.0f, cy, W, cy);

    // Diagonals (M/S cross)
    g.drawLine(0.0f, 0.0f, W, H);
    g.drawLine(W, 0.0f, 0.0f, H);

    // Labels (M, S, -S) — exact font and position from HTML
    g.setColour(juce::Colours::black.withAlpha(0.22f));
    g.setFont(juce::Font("Menlo", 8.0f, juce::Font::plain));

    g.drawText("M",  juce::Rectangle<float>(cx2 + 2.0f, 6.0f, 20.0f, 12.0f), juce::Justification::left, false);
    g.drawText("S",  juce::Rectangle<float>(W - 18.0f, cy - 14.0f, 20.0f, 12.0f), juce::Justification::left, false);
    g.drawText("-S", juce::Rectangle<float>(4.0f, cy - 14.0f, 20.0f, 12.0f), juce::Justification::left, false);

    // 7 animated correlation dots (exact math from HTML drawGonio)
    const float alpha = stankMode ? 0.82f : 0.65f;
    const juce::Colour dotColour = stankMode
        ? juce::Colour(0xFFE24B4A).withAlpha(alpha)   // red stank
        : juce::Colour(0xFF3B6D11).withAlpha(alpha);  // green console

    g.setColour(dotColour);

    for (int j = 0; j < 7; ++j)
    {
        const float L = 0.18f + rng.nextFloat() * 0.67f;
        const float R = L + (rng.nextFloat() * 0.4f - 0.2f); // nm() * 0.2

        const float m = (L + R) * 0.5f;
        const float s = (L - R) * 0.5f;

        const float px = cx2 + s * (W * 0.86f);
        const float py = cy - m * (H * 0.84f) + (rng.nextFloat() * 5.0f - 2.5f);

        g.fillEllipse(px - 1.5f, py - 1.5f, 3.0f, 3.0f);
    }
}

void GoniometerComponent::resized()
{
    // Pure custom paint — no child components needed
}
