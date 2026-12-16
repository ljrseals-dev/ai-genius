#!/usr/bin/env bash
# =============================================================================
# build_macos.sh — Motif Automix VST3/AU  macOS Release Build
# =============================================================================
# Usage:
#   ./build_macos.sh              # standard build
#   ./build_macos.sh --clean      # wipe build/ first
#   ./build_macos.sh --sign       # code-sign (needs CMOS_CODESIGN_ID set)
#   ./build_macos.sh --notarize   # sign + notarize (needs CMOS_APPLE_ID etc.)
#   ./build_macos.sh --pkg        # build + create installer .pkg
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

PROJECT="CMOS"
PRODUCT="Motif Automix"
VERSION="1.0.0"
BUILD_DIR="build"
ARTEFACTS="$BUILD_DIR/CMOS_artefacts/Release"
DIST_DIR="dist"

# ── Colours ──────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; AMBER='\033[0;33m'
BLUE='\033[0;34m'; BOLD='\033[1m'; RESET='\033[0m'
info()  { echo -e "${BLUE}▶ $*${RESET}"; }
ok()    { echo -e "${GREEN}✓ $*${RESET}"; }
warn()  { echo -e "${AMBER}⚠ $*${RESET}"; }
die()   { echo -e "${RED}✗ $*${RESET}" >&2; exit 1; }

# ── Parse args ────────────────────────────────────────────────────────────────
DO_CLEAN=0; DO_SIGN=0; DO_NOTARIZE=0; DO_PKG=0
for arg in "$@"; do
    case "$arg" in
        --clean)     DO_CLEAN=1 ;;
        --sign)      DO_SIGN=1 ;;
        --notarize)  DO_SIGN=1; DO_NOTARIZE=1 ;;
        --pkg)       DO_PKG=1 ;;
        *) warn "Unknown arg: $arg" ;;
    esac
done

echo ""
echo -e "${BOLD}╔══════════════════════════════════════╗${RESET}"
echo -e "${BOLD}║  CMOS Motif Automix  macOS Build     ║${RESET}"
echo -e "${BOLD}╚══════════════════════════════════════╝${RESET}"
echo ""

# ── Prerequisites ─────────────────────────────────────────────────────────────
info "Checking prerequisites…"
command -v cmake >/dev/null 2>&1 || die "cmake not found — brew install cmake"
command -v xcodebuild >/dev/null 2>&1 || die "Xcode command line tools not installed"
CMAKE_VER=$(cmake --version | head -1 | awk '{print $3}')
info "cmake $CMAKE_VER"

# JUCE detection
JUCE_PATH=""
if   [[ -f "../JUCE/CMakeLists.txt" ]]; then JUCE_PATH="../JUCE"
elif [[ -f "JUCE/CMakeLists.txt"    ]]; then JUCE_PATH="JUCE"
else
    die "JUCE not found.\n\n  git clone --depth 1 https://github.com/juce-framework/JUCE.git ../JUCE\n\nThen re-run this script."
fi
ok "JUCE found at $JUCE_PATH"

# ── Clean ─────────────────────────────────────────────────────────────────────
if [[ $DO_CLEAN -eq 1 ]]; then
    info "Cleaning build directory…"
    rm -rf "$BUILD_DIR"
    ok "Cleaned"
fi

# ── Configure ─────────────────────────────────────────────────────────────────
info "Configuring (Universal Binary: arm64 + x86_64)…"
cmake -B "$BUILD_DIR" \
    -DCMAKE_BUILD_TYPE=Release \
    -DJUCE_PATH="$(pwd)/$JUCE_PATH" \
    -DCMAKE_OSX_ARCHITECTURES="arm64;x86_64" \
    -DCMAKE_OSX_DEPLOYMENT_TARGET="10.13" \
    -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
    -G "Unix Makefiles"
ok "Configured"

# ── Build ─────────────────────────────────────────────────────────────────────
NPROC=$(sysctl -n hw.logicalcpu 2>/dev/null || echo 4)
info "Building with $NPROC cores…"
cmake --build "$BUILD_DIR" --config Release --parallel "$NPROC"
ok "Build complete"

# ── Verify artefacts ──────────────────────────────────────────────────────────
info "Verifying artefacts…"
VST3="$ARTEFACTS/VST3/$PRODUCT.vst3"
AU="$ARTEFACTS/AU/$PRODUCT.component"
SA="$ARTEFACTS/Standalone/$PRODUCT.app"

[[ -d "$VST3" ]] && ok "VST3: $VST3" || warn "VST3 not found (expected $VST3)"
[[ -d "$AU"   ]] && ok "AU:   $AU"   || warn "AU not found"
[[ -d "$SA"   ]] && ok "Standalone: $SA" || warn "Standalone not found"

# Verify universal binary
if [[ -d "$VST3" ]]; then
    MACHO=$(find "$VST3" -name "*.dylib" -o -name "$PRODUCT" 2>/dev/null | head -1)
    if [[ -n "$MACHO" ]]; then
        ARCHS=$(lipo -archs "$MACHO" 2>/dev/null || echo "unknown")
        if [[ "$ARCHS" == *"arm64"* && "$ARCHS" == *"x86_64"* ]]; then
            ok "Universal binary confirmed: $ARCHS"
        else
            warn "Not universal: $ARCHS"
        fi
    fi
fi

# ── Code signing ──────────────────────────────────────────────────────────────
if [[ $DO_SIGN -eq 1 ]]; then
    info "Code signing…"
    if [[ -z "${CMOS_CODESIGN_ID:-}" ]]; then
        die "Set CMOS_CODESIGN_ID:\n  export CMOS_CODESIGN_ID=\"Developer ID Application: Your Name (TEAMID)\""
    fi

    sign_bundle() {
        local bundle="$1"
        [[ -d "$bundle" ]] || { warn "Skipping (not found): $bundle"; return; }
        codesign --force --options runtime \
            --timestamp \
            --sign "$CMOS_CODESIGN_ID" \
            --deep "$bundle" \
            && ok "Signed: $(basename "$bundle")" \
            || die "Signing failed: $bundle"
    }

    sign_bundle "$VST3"
    sign_bundle "$AU"
    sign_bundle "$SA"

    # Verify signatures
    codesign --verify --deep --strict --verbose=2 "$VST3" 2>&1 | grep -q "valid" \
        && ok "VST3 signature valid" || warn "VST3 signature verification issue"
fi

# ── Notarize ──────────────────────────────────────────────────────────────────
if [[ $DO_NOTARIZE -eq 1 ]]; then
    info "Notarizing…"
    for v in CMOS_APPLE_ID CMOS_APPLE_TEAM_ID CMOS_APPLE_APP_PASSWORD; do
        [[ -n "${!v:-}" ]] || die "$v not set"
    done

    NOTARIZE_ZIP="/tmp/CMOS-$VERSION-notarize.zip"
    ditto -c -k --keepParent "$VST3" "$NOTARIZE_ZIP"

    xcrun notarytool submit "$NOTARIZE_ZIP" \
        --apple-id "$CMOS_APPLE_ID" \
        --team-id "$CMOS_APPLE_TEAM_ID" \
        --password "$CMOS_APPLE_APP_PASSWORD" \
        --wait

    [[ -d "$VST3" ]] && xcrun stapler staple "$VST3"
    [[ -d "$AU"   ]] && xcrun stapler staple "$AU"
    ok "Notarized"
fi

# ── Package ───────────────────────────────────────────────────────────────────
if [[ $DO_PKG -eq 1 ]]; then
    info "Packaging…"
    mkdir -p "$DIST_DIR"

    # ZIP for manual install
    ZIP="$DIST_DIR/CMOS-$VERSION-macos.zip"
    STAGING="/tmp/CMOS-staging-$$"
    mkdir -p "$STAGING"
    [[ -d "$VST3" ]] && cp -R "$VST3" "$STAGING/"
    [[ -d "$AU"   ]] && cp -R "$AU"   "$STAGING/"
    [[ -d "$SA"   ]] && cp -R "$SA"   "$STAGING/"
    cp LICENSE README.md "$STAGING/" 2>/dev/null || true
    ditto -c -k --keepParent "$STAGING" "$ZIP"
    rm -rf "$STAGING"
    ok "ZIP: $ZIP"

    # macOS installer .pkg (requires pkgbuild + productbuild)
    if command -v pkgbuild >/dev/null 2>&1; then
        PKG="$DIST_DIR/CMOS-$VERSION-macos-installer.pkg"
        SCRIPTS_DIR="$(mktemp -d)"

        # Post-install script: clear Audio Unit cache
        cat > "$SCRIPTS_DIR/postinstall" << 'POSTINSTALL'
#!/bin/bash
/bin/kill -9 $(pgrep -x "coreaudiod") 2>/dev/null || true
killall -9 AudioComponentRegistrar 2>/dev/null || true
exit 0
POSTINSTALL
        chmod +x "$SCRIPTS_DIR/postinstall"

        # VST3 component .pkg
        if [[ -d "$VST3" ]]; then
            pkgbuild \
                --root "$ARTEFACTS/VST3" \
                --install-location "/Library/Audio/Plug-Ins/VST3" \
                --identifier "com.therealla.motifautomix.vst3" \
                --version "$VERSION" \
                --scripts "$SCRIPTS_DIR" \
                "$DIST_DIR/cmos-vst3.pkg"
        fi

        # AU component .pkg
        if [[ -d "$AU" ]]; then
            pkgbuild \
                --root "$ARTEFACTS/AU" \
                --install-location "/Library/Audio/Plug-Ins/Components" \
                --identifier "com.therealla.motifautomix.au" \
                --version "$VERSION" \
                "$DIST_DIR/cmos-au.pkg"
        fi

        # Combine into product archive
        cat > "/tmp/cmos-dist.xml" << DISTXML
<?xml version="1.0" encoding="utf-8"?>
<installer-gui-script minSpecVersion="1">
    <title>Motif Automix $VERSION</title>
    <organization>com.therealla</organization>
    <domains enable_localSystem="true"/>
    <options customize="never" require-scripts="true"/>
    <choices-outline>
        <line choice="vst3"/>
        <line choice="au"/>
    </choices-outline>
    <choice id="vst3" title="VST3 Plugin" description="Install for all DAWs">
        <pkg-ref id="com.therealla.motifautomix.vst3"/>
    </choice>
    <choice id="au" title="Audio Unit (AU)" description="Logic Pro / GarageBand">
        <pkg-ref id="com.therealla.motifautomix.au"/>
    </choice>
    <pkg-ref id="com.therealla.motifautomix.vst3" version="$VERSION">cmos-vst3.pkg</pkg-ref>
    <pkg-ref id="com.therealla.motifautomix.au"   version="$VERSION">cmos-au.pkg</pkg-ref>
</installer-gui-script>
DISTXML

        productbuild \
            --distribution "/tmp/cmos-dist.xml" \
            --package-path "$DIST_DIR" \
            ${CMOS_CODESIGN_ID:+--sign "Developer ID Installer: ${CMOS_CODESIGN_ID#Developer ID Application: }"} \
            "$PKG" && ok "Installer: $PKG" || warn "productbuild failed (optional step)"

        rm -rf "$SCRIPTS_DIR" "/tmp/cmos-dist.xml" "$DIST_DIR/cmos-vst3.pkg" "$DIST_DIR/cmos-au.pkg"
    else
        warn "pkgbuild not found — skipping .pkg installer (ZIP only)"
    fi
fi

# ── Done ──────────────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}${GREEN}╔══════════════════════════════════════╗${RESET}"
echo -e "${BOLD}${GREEN}║  Build complete!                     ║${RESET}"
echo -e "${BOLD}${GREEN}╚══════════════════════════════════════╝${RESET}"
echo ""
echo "  VST3 → $VST3"
[[ -d "$AU" ]] && echo "  AU   → $AU"
[[ $DO_PKG -eq 1 ]] && ls -lh "$DIST_DIR"/ 2>/dev/null
echo ""
echo "  Quick test: Open your DAW and scan for 'Motif Automix'"
echo "  CLI test:   python automix_cli.py stems/ --preset CLEAN_CONSOLE"
echo ""
