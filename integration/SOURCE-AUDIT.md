# Source audit notes

## CMOS-VST3 archive
- Project identity in README: CMOS — Motif Automix VST3/AU v1.0.0.
- JUCE 8 is an external build prerequisite; README instructs cloning it beside the project.
- Processor uses JUCE AudioProcessorValueTreeState and a stereo main input/output.
- Processor reports `acceptsMidi() == false` and `producesMidi() == false`.
- Main DSP implementation is in `Source/DSP/AutoMixEngine.*`.
- Build and DAW-host validation were not run in this audit.

## Genius Brain archive
- Python package requires Python >=3.11 and declares no runtime dependencies.
- README documents MIDI/WAV export, composition/flow, offline mixer, provenance and safe output.
- README explicitly marks real-time audio output, GUI and real model providers as not done/stubs.
- Existing test suite: 60 passed in the supplied environment.

## Integration conclusion
The projects are complementary, but they are not currently plug-compatible. The robust first integration is file-based handoff through a DAW. Direct Python execution inside the plugin's real-time callback is explicitly out of scope.
