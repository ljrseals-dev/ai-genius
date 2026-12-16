cmake_minimum_required(VERSION 3.22)

# =============================================================================
# CMOS — Motif Automix  |  VST3/AU Plugin  |  Release Build
# Requires: CMake 3.22+, JUCE 8, C++17 compiler
# macOS: Xcode 14+ / clang  |  Windows: VS 2022 / MSVC or clang-cl
# =============================================================================

project(CMOS
    VERSION 1.0.0
    DESCRIPTION "Motif Automix — 100% Autonomous Console Mixing Plugin"
    LANGUAGES CXX
)

# ── C++ standard ──────────────────────────────────────────────────────────────
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# ── Platform deployment targets ───────────────────────────────────────────────
if(APPLE)
    set(CMAKE_OSX_DEPLOYMENT_TARGET "10.13" CACHE STRING "Minimum macOS version")
    set(CMAKE_OSX_ARCHITECTURES "arm64;x86_64" CACHE STRING "Universal binary")
endif()

# ── JUCE ──────────────────────────────────────────────────────────────────────
# Point JUCE_PATH to your local JUCE checkout. Priority order:
#   1. -DJUCE_PATH=/path/to/JUCE  (explicit override)
#   2. ../JUCE (sibling directory — matches README quick start)
#   3. JUCE/ (local submodule)
if(NOT DEFINED JUCE_PATH)
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../JUCE/CMakeLists.txt")
        set(JUCE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/../JUCE")
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/JUCE/CMakeLists.txt")
        set(JUCE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/JUCE")
    else()
        message(FATAL_ERROR
            "JUCE not found.\n"
            "Clone JUCE 8 next to this project:\n"
            "  git clone --depth 1 https://github.com/juce-framework/JUCE.git ../JUCE\n"
            "Or pass -DJUCE_PATH=/your/path/to/JUCE"
        )
    endif()
endif()

message(STATUS "JUCE path: ${JUCE_PATH}")
add_subdirectory(${JUCE_PATH} JUCE)

# ── Formats ───────────────────────────────────────────────────────────────────
# VST3  — universal, no Steinberg SDK needed (bundled in JUCE 8)
# AU    — macOS only, sign + sandbox properly for distribution
# Standalone — useful for testing without a DAW
set(CMOS_FORMATS VST3 Standalone)
if(APPLE)
    list(APPEND CMOS_FORMATS AU)
endif()

# ── Plugin target ─────────────────────────────────────────────────────────────
juce_add_plugin(CMOS
    # Identity
    COMPANY_NAME            "TheRealla"
    COMPANY_COPYRIGHT       "© 2026 TheRealla"
    COMPANY_WEBSITE         "https://github.com/TheRealla/cmos"
    COMPANY_EMAIL           ""

    # Plug-in metadata
    PLUGIN_MANUFACTURER_CODE "TRLA"
    PLUGIN_CODE              "CMIX"          # 4-char, must be unique
    FORMATS                  ${CMOS_FORMATS}
    PRODUCT_NAME             "Motif Automix"
    VERSION                  "1.0.0"

    # Capabilities
    IS_SYNTH                 FALSE
    NEEDS_MIDI_INPUT         FALSE
    NEEDS_MIDI_OUTPUT        FALSE
    IS_MIDI_EFFECT           FALSE
    EDITOR_WANTS_KEYBOARD_FOCUS FALSE

    # Sidechain (for de-esser / ducking)
    NEEDS_SIDECHAIN          TRUE

    # Latency (samples; set to 0 for zero-latency path, or lookahead samples)
    # JUCE_PLUGIN_INTRO_LATENCY  2048

    # VST3 category tags
    VST3_CATEGORIES          "Fx" "Dynamics" "EQ" "Mastering"

    # AU sub-type (kAudioUnitType_Effect)
    AU_MAIN_TYPE             "kAudioUnitType_Effect"

    # macOS bundle identifier (must match code-signing profile for AU)
    BUNDLE_ID                "com.therealla.motifautomix"

    # Xcode: copy after build to ~/Library/Audio/Plug-Ins/ for quick testing
    COPY_PLUGIN_AFTER_BUILD  TRUE
)

# ── JUCE module header ─────────────────────────────────────────────────────────
juce_generate_juce_header(CMOS)

# ── Sources ───────────────────────────────────────────────────────────────────
target_sources(CMOS PRIVATE
    Source/MotifAutomixPluginProcessor.cpp
    Source/MotifAutomixPluginEditor.cpp
    Source/DSP/AutoMixEngine.cpp
    Source/TrackChannelComponent.cpp
    Source/MasterMeterComponent.cpp
    Source/SpectrumComponent.cpp
    Source/GoniometerComponent.cpp
    Source/SectionTimelineComponent.cpp
)

# ── Include paths ─────────────────────────────────────────────────────────────
target_include_directories(CMOS PRIVATE
    Source
    Source/DSP
)

# ── Compile definitions ───────────────────────────────────────────────────────
target_compile_definitions(CMOS PRIVATE
    # JUCE feature flags
    JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0
    JUCE_VST3_CAN_REPLACE_VST2=0
    JUCE_DISPLAY_SPLASH_SCREEN=0
    JUCE_REPORT_APP_USAGE=0

    # Enable SIMD in juce_dsp (SSE2 / NEON)
    JUCE_DSP_USE_SIMD=1

    # Denormal protection
    JUCE_ENABLE_REPAINT_DEBUGGING=0

    # Plugin version string (accessible in code as CMOS_VERSION_STRING)
    CMOS_VERSION_STRING="1.0.0"
    CMOS_BUILD_DATE=__DATE__
)

# ── JUCE module linkage ───────────────────────────────────────────────────────
target_link_libraries(CMOS PRIVATE
    juce::juce_audio_utils        # AudioProcessor, AudioProcessorEditor
    juce::juce_dsp                # dsp:: namespace (IIR, compressor, gain, reverb…)
    juce::juce_audio_processors   # AudioProcessorGraph etc.

    # JUCE recommended defaults
    juce::juce_recommended_config_flags
    juce::juce_recommended_lto_flags
    juce::juce_recommended_warning_flags
)

# ── Platform-specific flags ───────────────────────────────────────────────────
if(MSVC)
    target_compile_options(CMOS PRIVATE
        /W3          # reasonable warnings
        /arch:AVX2   # enable SIMD (drop to /arch:SSE2 for older CPUs)
        /fp:fast
    )
    # Link-time code generation for release
    target_compile_options(CMOS PRIVATE $<$<CONFIG:Release>:/GL>)
    target_link_options(CMOS PRIVATE $<$<CONFIG:Release>:/LTCG>)
endif()

if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|AppleClang|GNU")
    target_compile_options(CMOS PRIVATE
        -Wall -Wextra -Wno-unused-parameter
        $<$<CONFIG:Release>:-O3 -ffast-math>
        $<$<CONFIG:Debug>:-O0 -g>
    )
endif()

# ── macOS code-signing (optional, set env vars to enable) ─────────────────────
# Set CMOS_CODESIGN_ID to your Apple Developer ID in your environment:
#   export CMOS_CODESIGN_ID="Developer ID Application: Your Name (TEAMID)"
# Then re-run cmake.
if(APPLE AND DEFINED ENV{CMOS_CODESIGN_ID})
    message(STATUS "Code-signing with: $ENV{CMOS_CODESIGN_ID}")
    set_target_properties(CMOS PROPERTIES
        XCODE_ATTRIBUTE_CODE_SIGN_IDENTITY "$ENV{CMOS_CODESIGN_ID}"
        XCODE_ATTRIBUTE_CODE_SIGN_STYLE    "Manual"
        XCODE_ATTRIBUTE_ENABLE_HARDENED_RUNTIME YES
        XCODE_ATTRIBUTE_DEVELOPMENT_TEAM   "$ENV{CMOS_TEAM_ID}"
    )
endif()

# ── Install rules ─────────────────────────────────────────────────────────────
# cmake --install build --prefix /path/to/install
include(GNUInstallDirs)

if(APPLE)
    install(
        DIRECTORY "${CMAKE_BINARY_DIR}/CMOS_artefacts/Release/VST3/Motif Automix.vst3"
        DESTINATION "/Library/Audio/Plug-Ins/VST3"
        USE_SOURCE_PERMISSIONS
        OPTIONAL
    )
    install(
        DIRECTORY "${CMAKE_BINARY_DIR}/CMOS_artefacts/Release/AU/Motif Automix.component"
        DESTINATION "/Library/Audio/Plug-Ins/Components"
        USE_SOURCE_PERMISSIONS
        OPTIONAL
    )
elseif(WIN32)
    install(
        DIRECTORY "${CMAKE_BINARY_DIR}/CMOS_artefacts/Release/VST3/Motif Automix.vst3"
        DESTINATION "C:/Program Files/Common Files/VST3"
        USE_SOURCE_PERMISSIONS
        OPTIONAL
    )
endif()

# ── Summary ───────────────────────────────────────────────────────────────────
message(STATUS "")
message(STATUS "=== CMOS Motif Automix Build Config ===")
message(STATUS "  Version   : ${PROJECT_VERSION}")
message(STATUS "  Formats   : ${CMOS_FORMATS}")
message(STATUS "  Build type: ${CMAKE_BUILD_TYPE}")
if(APPLE)
message(STATUS "  Archs     : ${CMAKE_OSX_ARCHITECTURES}")
message(STATUS "  macOS min : ${CMAKE_OSX_DEPLOYMENT_TARGET}")
endif()
message(STATUS "  JUCE path : ${JUCE_PATH}")
message(STATUS "========================================")
message(STATUS "")
