// Source/MotifAutomixPluginEditor.cpp
#include "MotifAutomixPluginEditor.h"

#include "TrackChannelComponent.h"
#include "MasterMeterComponent.h"
#include "SpectrumComponent.h"
#include "GoniometerComponent.h"
#include "SectionTimelineComponent.h"

MotifAutomixPluginEditor::MotifAutomixPluginEditor(MotifAutomixPluginProcessor& p)
    : AudioProcessorEditor(&p),
      processor(p)
{
    setSize(920, 620);
    setResizable(false, false);

    // === HEADER ===
    logoLabel.setText("MOTIF AUTOMIX", juce::dontSendNotification);
    logoLabel.setFont(juce::Font("Menlo", 18.0f, juce::Font::bold));
    logoLabel.setColour(juce::Label::textColourId, juce::Colours::black);
    addAndMakeVisible(logoLabel);

    presetCombo.addItemList({"Clean Console", "Punchy Bus", "Warm Tape", "Broadcast", "STANK FUNK"}, 1);
    presetCombo.setSelectedId(1);
    presetCombo.addListener(this);
    addAndMakeVisible(presetCombo);

    analyzeBtn.onClick = [this]() { startTimer(16); };  // simulate analysis
    mixBtn.onClick = [this]() { mixBtn.setToggleState(!mixBtn.getToggleState(), juce::dontSendNotification); };
    stankBtn.onClick = [this]()
    {
        stankMode = !stankMode;
        updateStankModeUI();
        processor.dspEngine.setStankMode(stankMode);
    };

    addAndMakeVisible(analyzeBtn);
    addAndMakeVisible(mixBtn);
    addAndMakeVisible(stankBtn);

    // === TRACKS ===
    buildTrackChannels();
    trackViewport.setViewedComponent(&trackContainer, false);
    trackViewport.setScrollBarsShown(false, true);
    addAndMakeVisible(trackViewport);

    // === MASTER ===
    masterMeter = std::make_unique<MasterMeterComponent>();
    addAndMakeVisible(*masterMeter);

    // === ANALYSIS ===
    spectrum = std::make_unique<SpectrumComponent>();
    gonio = std::make_unique<GoniometerComponent>();
    addAndMakeVisible(*spectrum);
    addAndMakeVisible(*gonio);

    buildStatsPanel();
    addAndMakeVisible(statsPanel);

    // === TIMELINE ===
    timeline = std::make_unique<SectionTimelineComponent>();
    addAndMakeVisible(*timeline);

    // Live animation setup
    trackLevels.resize(8, 0.62f);
    trackGR.resize(8, 0.0f);

    startTimer(16); // ~60 fps, matches HTML animation
}

MotifAutomixPluginEditor::~MotifAutomixPluginEditor()
{
    stopTimer();
}

void MotifAutomixPluginEditor::paint(juce::Graphics& g)
{
    g.fillAll(juce::Colour(0xFFEBE9E4)); // background-tertiary from HTML
}

void MotifAutomixPluginEditor::resized()
{
    auto area = getLocalBounds().reduced(8);

    // Header
    auto header = area.removeFromTop(42);
    logoLabel.setBounds(header.removeFromLeft(180));
    presetCombo.setBounds(header.removeFromLeft(160));
    analyzeBtn.setBounds(header.removeFromLeft(90));
    mixBtn.setBounds(header.removeFromLeft(80));
    stankBtn.setBounds(header.removeFromLeft(110));

    // Body: tracks + master
    auto body = area.removeFromTop(210);
    trackViewport.setBounds(body.removeFromLeft(720));
    trackContainer.setBounds(0, 0, 8 * 60, 210);
    masterMeter->setBounds(body);

    // Analysis section
    auto anal = area.removeFromTop(130);
    spectrum->setBounds(anal.removeFromLeft(static_cast<int>(anal.getWidth() * 0.62f)));
    gonio->setBounds(anal.removeFromLeft(130));
    statsPanel.setBounds(anal);

    // Timeline at bottom
    timeline->setBounds(area);
}

void MotifAutomixPluginEditor::timerCallback()
{
    phase += 0.038f;

    // Track meters (exact HTML tick() logic)
    for (int i = 0; i < 8; ++i)
    {
        float base = 0.72f * (trackChannels[i]->fader.getValue() / 100.0f);
        float env = 0.5f + 0.38f * std::abs(std::sin(phase * (0.22f + i * 0.055f)));
        float sig = juce::jlimit(0.0f, 1.0f, base * env + (juce::Random::getSystemRandom().nextFloat() * 0.14f - 0.07f) * base);

        trackLevels[i] = juce::jlimit(0.0f, 1.0f, trackLevels[i] * 0.68f + sig * 0.32f);
        trackGR[i] = sig > 0.68f ? (sig - 0.68f) * 0.7f : 0.0f;

        trackChannels[i]->updateMeters(trackLevels[i], trackGR[i]);
    }

    // Master meter update
    float ms = 0.62f + 0.16f * std::abs(std::sin(phase * 0.32f)) + (juce::Random::getSystemRandom().nextFloat() * 0.07f - 0.035f);
    masterMeter->updateMeters(ms, juce::jlimit(0.0f, 1.0f, ms + (juce::Random::getSystemRandom().nextFloat() * 0.08f - 0.04f)), stankMode);

    // Spectrum data (matches HTML pink + boost + stank scaling)
    juce::Array<float> spData;
    for (int f = 0; f < 80; ++f)
    {
        float fr = std::pow(10.0f, 1.3f + static_cast<float>(f) / 80.0f * 2.98f);
        float pink = 1.0f / std::sqrt(fr / 100.0f);
        float boost = (f > 34 && f < 50) ? 1.38f : (f < 4 ? 0.55f : 1.0f);
        spData.add((0.26f + juce::Random::getSystemRandom().nextFloat() * 0.32f) * pink * boost * (stankMode ? 1.18f : 1.0f));
    }
    spectrum->updateData(spData, stankMode);

    // Goniometer + Timeline
    gonio->setStankMode(stankMode);
    gonio->repaint();
    timeline->repaint();
}

void MotifAutomixPluginEditor::comboBoxChanged(juce::ComboBox* comboBoxThatHasChanged)
{
    if (comboBoxThatHasChanged == &presetCombo)
    {
        if (presetCombo.getSelectedId() == 5) // STANK FUNK
            stankMode = true;
        else if (stankMode)
            stankMode = false;

        updateStankModeUI();
        processor.dspEngine.setPreset(presetCombo.getText());
    }
}

void MotifAutomixPluginEditor::updateStankModeUI()
{
    stankBtn.setToggleState(stankMode, juce::dontSendNotification);
    stankBtn.setButtonText(stankMode ? "★ STANK ON" : "STANK MODE");

    for (auto* ch : trackChannels)
        ch->setStankMode(stankMode);
}

void MotifAutomixPluginEditor::buildTrackChannels()
{
    const char* names[8] = {"KICK", "SNARE", "BASS", "GTR", "KEYS", "L.VOX", "BGVOX", "ROOM"};
    const juce::Colour colours[8] = {
        juce::Colour(0xFFE24B4A), juce::Colour(0xFFBA7517), juce::Colour(0xFF639922),
        juce::Colour(0xFF185FA5), juce::Colour(0xFF533AB7), juce::Colour(0xFF993556),
        juce::Colour(0xFF0F6E56), juce::Colour(0xFF3C3489)
    };

    for (int i = 0; i < 8; ++i)
    {
        auto* ch = new TrackChannelComponent(names[i], colours[i]);
        trackChannels.add(ch);
        trackContainer.addAndMakeVisible(ch);
        ch->setBounds(i * 60, 0, 58, 210);
    }
}

void MotifAutomixPluginEditor::buildStatsPanel()
{
    statsPanel.setSize(128, 130);
    // You can add Labels for Integrated LUFS, Crest Factor, etc. here if desired
}
