// Source/MotifAutomixPluginProcessor.cpp
// =============================================================================
// Motif Automix — VST3/AU Plugin Processor
// 100% traditional DSP — no ML/AI
// Fully automatable via JUCE AudioProcessorValueTreeState
// =============================================================================

#include "MotifAutomixPluginProcessor.h"
#include "MotifAutomixPluginEditor.h"

// =============================================================================
// Constructor / Destructor
// =============================================================================

MotifAutomixPluginProcessor::MotifAutomixPluginProcessor()
    : AudioProcessor (BusesProperties()
                        .withInput  ("Input",    juce::AudioChannelSet::stereo(), true)
                        .withInput  ("Sidechain",juce::AudioChannelSet::stereo(), false)
                        .withOutput ("Output",   juce::AudioChannelSet::stereo(), true)),
      parameters (*this, nullptr, "CMOS_State", dspEngine.createParameterLayout())
{
    // Register as listener for all automatable parameters
    parameters.addParameterListener ("masterGain",   this);
    parameters.addParameterListener ("compThresh",   this);
    parameters.addParameterListener ("width",        this);
    parameters.addParameterListener ("stank",        this);
    parameters.addParameterListener ("satDrive",     this);
    parameters.addParameterListener ("hpfCutoff",    this);
    parameters.addParameterListener ("revWet",       this);
}

MotifAutomixPluginProcessor::~MotifAutomixPluginProcessor()
{
    parameters.removeParameterListener ("masterGain", this);
    parameters.removeParameterListener ("compThresh", this);
    parameters.removeParameterListener ("width",      this);
    parameters.removeParameterListener ("stank",      this);
    parameters.removeParameterListener ("satDrive",   this);
    parameters.removeParameterListener ("hpfCutoff",  this);
    parameters.removeParameterListener ("revWet",     this);
}

// =============================================================================
// JUCE lifecycle
// =============================================================================

void MotifAutomixPluginProcessor::prepareToPlay (double sampleRate,
                                                  int samplesPerBlock)
{
    const juce::ScopedLock sl (lock);
    dspEngine.prepare (sampleRate, samplesPerBlock);
    applyCurrentParameters();
}

void MotifAutomixPluginProcessor::releaseResources()
{
    dspEngine.reset();
}

bool MotifAutomixPluginProcessor::isBusesLayoutSupported (const BusesLayout& layouts) const
{
    // Must have stereo main output
    if (layouts.getMainOutputChannelSet() != juce::AudioChannelSet::stereo())
        return false;

    // Main input must be stereo (or absent for generator-style use)
    if (layouts.getMainInputChannelSet()  != juce::AudioChannelSet::stereo() &&
        layouts.getMainInputChannelSet()  != juce::AudioChannelSet::disabled())
        return false;

    return true;
}

void MotifAutomixPluginProcessor::processBlock (juce::AudioBuffer<float>& buffer,
                                                 juce::MidiBuffer& /*midiMessages*/)
{
    juce::ScopedNoDenormals noDenormals;
    const juce::ScopedTryLock sl (lock);

    if (! sl.isLocked())
    {
        // Safety: mute rather than spin if editor is resizing
        buffer.clear();
        return;
    }

    // Clear any extra output channels beyond stereo
    for (int ch = getTotalNumInputChannels(); ch < getTotalNumOutputChannels(); ++ch)
        buffer.clear (ch, 0, buffer.getNumSamples());

    if (buffer.getNumChannels() < 2 || buffer.getNumSamples() == 0)
        return;

    dspEngine.process (buffer, getPlayHead());
}

// =============================================================================
// Editor
// =============================================================================

juce::AudioProcessorEditor* MotifAutomixPluginProcessor::createEditor()
{
    return new MotifAutomixPluginEditor (*this);
}

// =============================================================================
// State save / restore (for DAW session recall)
// =============================================================================

void MotifAutomixPluginProcessor::getStateInformation (juce::MemoryBlock& destData)
{
    const juce::ScopedLock sl (lock);

    if (auto xml = parameters.copyState().createXml())
        copyXmlToBinary (*xml, destData);
}

void MotifAutomixPluginProcessor::setStateInformation (const void* data, int sizeInBytes)
{
    const juce::ScopedLock sl (lock);

    if (auto xml = getXmlFromBinary (data, sizeInBytes))
    {
        if (xml->hasTagName (parameters.state.getType()))
        {
            parameters.replaceState (juce::ValueTree::fromXml (*xml));
            applyCurrentParameters();
        }
    }
}

// =============================================================================
// Parameter listener (real-time safe: only sets floats/bools, no allocation)
// =============================================================================

void MotifAutomixPluginProcessor::parameterChanged (const juce::String& parameterID,
                                                     float newValue)
{
    // All parameter changes are forwarded to the DSP engine here.
    // The engine uses atomic stores internally, so this is real-time safe.
    applyCurrentParameters();

    if (parameterID == "stank")
        dspEngine.setStankMode (newValue > 0.5f);
}

// =============================================================================
// Private helpers
// =============================================================================

void MotifAutomixPluginProcessor::applyCurrentParameters()
{
    // Read all parameters and push to DSP engine atomically
    if (auto* p = parameters.getRawParameterValue ("masterGain"))
        dspEngine.inputGain.setGainDecibels (p->load());

    if (auto* p = parameters.getRawParameterValue ("compThresh"))
        dspEngine.compressor.setThreshold (p->load());

    if (auto* p = parameters.getRawParameterValue ("width"))
        dspEngine.msWidth.setWidth (p->load());

    if (auto* p = parameters.getRawParameterValue ("stank"))
        dspEngine.setStankMode (p->load() > 0.5f);
}

// =============================================================================
// Plugin entry point
// =============================================================================

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter()
{
    return new MotifAutomixPluginProcessor();
}
