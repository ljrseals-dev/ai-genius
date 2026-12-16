// Source/SpectrumComponent.cpp
#include "SpectrumComponent.h"

SpectrumComponent::SpectrumComponent()
{
    spectrumData.resize(80, 0.3f);
    rawData.resize(80, 0.3f);

    // Pre-compute log frequency scaling exactly as in the HTML demo
    for (int i = 0; i < 80; ++i)
    {
        const float exponent = 1.3f + (static_cast<float>(i) / 80.0f) * 2.98f;
        freqPositions[i] = std::pow(10.0f, exponent); // used only for visual reference
    }

    setOpaque(true);
}

void SpectrumComponent::updateData(const juce::Array<float>& newData, bool isStankMode)
{
    jassert(newData.size() == 80);

    stankMode = isStankMode;

    for (int i = 0; i < 80; ++i)
    {
        // Smoothing identical to JS: spS[f] = sm(spS[f], spD[f], 0.16)
        rawData[i] = newData[i];
        spectrumData[i] = spectrumData[i] * 0.84f + newData[i] * 0.16f;
    }

    repaint();
}

void SpectrumComponent::paint(juce::Graphics& g)
{
    const auto bounds = getLocalBounds().toFloat();
    const float W = bounds.getWidth();
    const float H = bounds.getHeight();
    const float barWidth = W / 80.0f;

    // Background
    g.fillAll(juce::Colour(0xFFEBE9E4)); // tertiary background (matches HTML)

    // Grid lines (25%, 50%, 75%)
    g.setColour(juce::Colours::black.withAlpha(0.05f));
    g.drawHorizontalLine(static_cast<int>(H * 0.25f), 0.0f, W);
    g.drawHorizontalLine(static_cast<int>(H * 0.5f),  0.0f, W);
    g.drawHorizontalLine(static_cast<int>(H * 0.75f), 0.0f, W);

    // Frequency labels (exactly like HTML)
    g.setColour(juce::Colours::black.withAlpha(0.22f));
    g.setFont(juce::Font("Menlo", 8.0f, juce::Font::plain));
    g.drawText("100",  juce::Rectangle<float>(W * 0.17f - 12, H - 12, 24, 12), juce::Justification::centred, false);
    g.drawText("1k",   juce::Rectangle<float>(W * 0.51f - 12, H - 12, 24, 12), juce::Justification::centred, false);
    g.drawText("10k",  juce::Rectangle<float>(W * 0.84f - 12, H - 12, 24, 12), juce::Justification::centred, false);

    // Spectrum bars
    for (int i = 0; i < 80; ++i)
    {
        const float v = spectrumData[i];                     // smoothed height
        const float barH = v * (H - 14.0f);                  // leave room for labels

        juce::Colour barColour;
        if (stankMode)
        {
            // HSL exactly as in HTML demo
            const float hue = 18.0f + static_cast<float>(i) * 1.1f;
            barColour = juce::Colour::fromHSV(hue / 360.0f, 0.78f, 0.50f, 1.0f);
        }
        else
        {
            barColour = (v > 0.72f) ? juce::Colour(0xFFE24B4A)   // red
                      : (v > 0.50f) ? juce::Colour(0xFFBA7517)   // orange
                                    : juce::Colour(0xFF3B6D11);  // green
        }

        g.setColour(barColour);
        g.fillRect(static_cast<float>(i) * barWidth,
                   H - 12.0f - barH,
                   std::max(1.0f, barWidth - 0.5f),
                   barH);

        // Raw peak dot (spD line in HTML)
        g.setColour(juce::Colours::black.withAlpha(0.28f));
        const float peakY = H - 12.0f - rawData[i] * (H - 14.0f);
        g.fillRect(static_cast<float>(i) * barWidth,
                   peakY,
                   std::max(1.0f, barWidth - 0.5f),
                   1.0f);
    }
}

void SpectrumComponent::resized()
{
    // No child components — pure custom paint
}
