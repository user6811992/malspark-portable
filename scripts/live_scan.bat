@echo off
REM Live LLM scan: start llama-server and run a real scan (no --mock).
REM Usage: live_scan.bat [model_path]
REM Default model: D:\AiModels\Uncensored\LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf

set MODEL=%~1
if "%MODEL%"=="" set MODEL=D:\AiModels\Uncensored\LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf

set LLAMA_SERVER=C:\Users\poonjab\AppData\Local\AegisAi Harness\data\backends\llama.cpp\llama-server.exe
set MALSPARK=C:\Users\poonjab\AppData\Local\Temp\opencode\malspark-portable\dist\malspark-portable.exe
set GGUF_RADAR=C:\Users\poonjab\AppData\Local\Temp\opencode\malspark-sandbox\repo\.venv\Scripts\gguf-radar.exe

REM Set environment for local LLM (nested config: LLM__OPENAI__*)
for %%F in ("%MODEL%") do set MODEL_NAME=%%~nF
set LLM__PROVIDER=openai
set LLM__OPENAI__BASE_URL=http://localhost:8080/v1
set LLM__OPENAI__API_KEY=dummy
set LLM__OPENAI__EXPERT_MODEL=%MODEL_NAME%
set LLM__OPENAI__JUDGE_MODEL=%MODEL_NAME%
set SANDBOX__PROVIDER=mock
set STATIC__PROVIDER=ghidra
set GGUF_RADAR_PATH=%GGUF_RADAR%

echo Checking llama-server...
if not exist "%LLAMA_SERVER%" (
    echo ERROR: llama-server not found at %LLAMA_SERVER%
    pause
    exit /b 1
)

echo Checking model...
if not exist "%MODEL%" (
    echo ERROR: Model not found: %MODEL%
    pause
    exit /b 1
)

echo Starting llama-server...
start /B "" "%LLAMA_SERVER%" -m "%MODEL%" -ngl 99 -c 4096 --port 8080

echo Waiting for server to be ready...
timeout /t 10 /nobreak >nul

echo Running scan...
"%MALSPARK%" scan "%MODEL%" --output scan_output.json --report scan_report.md

set EXITCODE=%ERRORLEVEL%
echo.
echo Scan completed with exit code: %EXITCODE%

echo Stopping llama-server...
taskkill /IM llama-server.exe /F >nul 2>&1

pause
exit /b %EXITCODE%