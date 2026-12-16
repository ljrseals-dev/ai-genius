@echo off
:: =============================================================================
:: build_windows.bat — Motif Automix VST3  Windows Release Build
:: =============================================================================
:: Usage:
::   build_windows.bat           — standard Release build
::   build_windows.bat clean     — wipe build\ first
::   build_windows.bat pkg       — build + zip dist package
:: Requirements: CMake 3.22+, Visual Studio 2022 (or 2019), JUCE 8
:: =============================================================================

setlocal EnableDelayedExpansion

set PROJECT=CMOS
set PRODUCT=Motif Automix
set VERSION=1.0.0
set BUILD_DIR=build
set DIST_DIR=dist

:: ── Parse args ────────────────────────────────────────────────────────────────
set DO_CLEAN=0
set DO_PKG=0
for %%A in (%*) do (
    if /I "%%A"=="clean" set DO_CLEAN=1
    if /I "%%A"=="pkg"   set DO_PKG=1
)

echo.
echo ============================================
echo   CMOS Motif Automix  Windows Build
echo ============================================
echo.

:: ── Check cmake ───────────────────────────────────────────────────────────────
where cmake >nul 2>&1
if errorlevel 1 (
    echo [ERROR] cmake not found.
    echo   Download from https://cmake.org/download/
    echo   Or: winget install Kitware.CMake
    exit /b 1
)
for /f "tokens=3" %%v in ('cmake --version ^| findstr version') do set CMAKE_VER=%%v
echo [OK] cmake %CMAKE_VER%

:: ── Detect Visual Studio generator ───────────────────────────────────────────
set VS_GENERATOR=
:: Try VS 2022 first, then 2019
for /f "usebackq tokens=*" %%P in (`where /r "%ProgramFiles(x86)%\Microsoft Visual Studio" VsDevCmd.bat 2^>nul`) do (
    if "!VS_GENERATOR!"=="" (
        echo %%P | findstr /i "2022" >nul && set VS_GENERATOR=Visual Studio 17 2022
        echo %%P | findstr /i "2019" >nul && if "!VS_GENERATOR!"=="" set VS_GENERATOR=Visual Studio 16 2019
    )
)
if "!VS_GENERATOR!"=="" (
    echo [WARN] Could not detect Visual Studio — using Ninja if available
    where ninja >nul 2>&1 && set VS_GENERATOR=Ninja || (
        echo [ERROR] Neither Visual Studio nor Ninja found.
        echo   Install Visual Studio 2022: https://visualstudio.microsoft.com/
        exit /b 1
    )
)
echo [OK] Generator: !VS_GENERATOR!

:: ── Detect JUCE ───────────────────────────────────────────────────────────────
set JUCE_PATH=
if exist "..\JUCE\CMakeLists.txt"  set JUCE_PATH=..\JUCE
if exist "JUCE\CMakeLists.txt"     set JUCE_PATH=JUCE
if "!JUCE_PATH!"=="" (
    echo [ERROR] JUCE not found.
    echo.
    echo   git clone --depth 1 https://github.com/juce-framework/JUCE.git ..\JUCE
    echo.
    exit /b 1
)
echo [OK] JUCE at !JUCE_PATH!

:: ── Clean ─────────────────────────────────────────────────────────────────────
if %DO_CLEAN%==1 (
    echo [INFO] Cleaning build directory...
    if exist "%BUILD_DIR%" rmdir /s /q "%BUILD_DIR%"
    echo [OK] Cleaned
)

:: ── Configure ─────────────────────────────────────────────────────────────────
echo [INFO] Configuring...
if "!VS_GENERATOR!"=="Ninja" (
    cmake -B "%BUILD_DIR%" ^
        -DCMAKE_BUILD_TYPE=Release ^
        -DJUCE_PATH="!JUCE_PATH!" ^
        -DCMAKE_EXPORT_COMPILE_COMMANDS=ON ^
        -G Ninja
) else (
    cmake -B "%BUILD_DIR%" ^
        -DJUCE_PATH="!JUCE_PATH!" ^
        -DCMAKE_EXPORT_COMPILE_COMMANDS=ON ^
        -G "!VS_GENERATOR!" ^
        -A x64
)
if errorlevel 1 (
    echo [ERROR] CMake configuration failed.
    exit /b 1
)
echo [OK] Configured

:: ── Build ─────────────────────────────────────────────────────────────────────
echo [INFO] Building Release...
cmake --build "%BUILD_DIR%" --config Release --parallel
if errorlevel 1 (
    echo [ERROR] Build failed.
    exit /b 1
)
echo [OK] Build complete

:: ── Verify artefacts ──────────────────────────────────────────────────────────
set ARTEFACTS=%BUILD_DIR%\CMOS_artefacts\Release
set VST3=%ARTEFACTS%\VST3\%PRODUCT%.vst3

echo [INFO] Checking artefacts...
if exist "%VST3%" (
    echo [OK] VST3: %VST3%
) else (
    echo [WARN] VST3 not found at expected path: %VST3%
    echo        Check %ARTEFACTS%\VST3\
)

:: ── Package ───────────────────────────────────────────────────────────────────
if %DO_PKG%==1 (
    echo [INFO] Packaging...
    if not exist "%DIST_DIR%" mkdir "%DIST_DIR%"

    :: Use PowerShell to create zip
    set ZIP=%DIST_DIR%\CMOS-%VERSION%-windows.zip

    powershell -NoProfile -Command ^
        "$src='%ARTEFACTS%\VST3'; $dst='%ZIP%'; " ^
        "if(Test-Path $src){Compress-Archive -Force -Path $src -DestinationPath $dst; Write-Host '[OK] ZIP created: '$dst}" ^
        "else{Write-Host '[WARN] VST3 artefact not found — skipping ZIP'}"

    :: Optionally install to system VST3 folder
    set SYSTEM_VST3=C:\Program Files\Common Files\VST3
    echo.
    echo To install system-wide, run as Administrator:
    echo   xcopy /E /I /Y "%VST3%" "!SYSTEM_VST3!\%PRODUCT%.vst3\"
    echo.
)

:: ── Done ──────────────────────────────────────────────────────────────────────
echo.
echo ============================================
echo   Build complete!
echo ============================================
echo.
echo   VST3: %VST3%
if %DO_PKG%==1 (
    if exist "%DIST_DIR%" dir /b "%DIST_DIR%"
)
echo.
echo   Quick test: Open your DAW and scan VST3 plugins
echo   CLI test:   python automix_cli.py stems\ --preset CLEAN_CONSOLE
echo.
endlocal
