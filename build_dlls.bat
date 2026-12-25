@echo off
setlocal
:: Builds the C sources in native\ into app\dll\.
:: Needs 64-bit MinGW GCC (MSYS2 UCRT64). Close the app first: it locks the DLLs.

:: Put MSYS2 first: gcc fails silently if it picks up another toolchain's DLLs
if exist "C:\msys64\ucrt64\bin\gcc.exe" set "PATH=C:\msys64\ucrt64\bin;%PATH%"
where gcc >nul 2>&1 || (
    echo gcc not found. Install MSYS2, then run: pacman -S mingw-w64-ucrt-x86_64-gcc
    exit /b 1
)

set "SRC=%~dp0native"
set "OUT=%~dp0app\dll"
set "FLAGS=-shared -O2 -s -static-libgcc"
if not exist "%OUT%" mkdir "%OUT%"

echo Building parser_new.dll...
gcc %FLAGS% "%SRC%\savefile\parser.c" -o "%OUT%\parser_new.dll" || goto :fail

:: get_deltas_avx uses AVX2 intrinsics, which do not compile without -mavx2
echo Building compare_avx.dll...
gcc %FLAGS% -mavx2 "%SRC%\live_memory\compare.c" -o "%OUT%\compare_avx.dll" || goto :fail

echo Done. DLLs are in "%OUT%"
exit /b 0

:fail
echo Build failed.
exit /b 1
