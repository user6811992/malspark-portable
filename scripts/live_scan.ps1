# Live LLM scan: start llama-server and run a real scan (no --mock).
# Usage:
#   .\scripts\live_scan.ps1
#   .\scripts\live_scan.ps1 -Model "D:\AiModels\Uncensored\Qwen3-1.7B-Q8_0.gguf"
# Note: If scripts are disabled, run: powershell -ExecutionPolicy Bypass -File .\scripts\live_scan.ps1

param(
    [string]$Model = "D:\AiModels\Uncensored\LFM3-1.7B-Uncensored-AD-Q4_K_M.gguf",
    [int]$Port = 8080,
    [int]$Ctx = 4096,
    [int]$Ngl = 99,
    [int]$Timeout = 120
)

$llamaServer = "C:\Users\poonjab\AppData\Local\AegisAi Harness\data\backends\llama.cpp\llama-server.exe"
$malspark = "C:\Users\poonjab\AppData\Local\Temp\opencode\malspark-portable\dist\malspark-portable.exe"
$ggufRadar = "C:\Users\poonjab\AppData\Local\Temp\opencode\malspark-sandbox\repo\.venv\Scripts\gguf-radar.exe"

if (-not (Test-Path $llamaServer)) {
    Write-Error "llama-server not found at: $llamaServer"
    exit 1
}
if (-not (Test-Path $Model)) {
    Write-Error "Model not found: $Model"
    exit 1
}

# Derive model name from filename
$modelName = [System.IO.Path]::GetFileNameWithoutExtension($Model)

# Set environment variables for local LLM
$env:LLM__PROVIDER = "openai"
$env:LLM__OPENAI__BASE_URL = "http://localhost:$Port/v1"
$env:LLM__OPENAI__API_KEY = "dummy"
$env:LLM__OPENAI__EXPERT_MODEL = $modelName
$env:LLM__OPENAI__JUDGE_MODEL = $modelName
$env:SANDBOX__PROVIDER = "mock"
$env:STATIC__PROVIDER = "ghidra"
if (Test-Path $ggufRadar) {
    $env:GGUF_RADAR_PATH = $ggufRadar
}

Write-Host "Environment configured for local LLM:"
Write-Host "  LLM__PROVIDER = openai"
Write-Host "  LLM__OPENAI__BASE_URL = http://localhost:$Port/v1"
Write-Host "  LLM__OPENAI__EXPERT_MODEL = $modelName"
Write-Host "  LLM__OPENAI__JUDGE_MODEL = $modelName"
Write-Host "  SANDBOX__PROVIDER = mock"
Write-Host "  STATIC__PROVIDER = ghidra"

# Check if server already running
$serverProc = $null
try {
    $health = Invoke-WebRequest -Uri "http://localhost:$Port/health" -TimeoutSec 2 -ErrorAction Stop
    Write-Host "`nllama-server already running on port $Port"
} catch {
    Write-Host "`nStarting llama-server on port $Port..."
    $serverArgs = @("-m", $Model, "-ngl", $Ngl, "-c", $Ctx, "--port", $Port)
    $serverProc = Start-Process -FilePath $llamaServer -ArgumentList $serverArgs -PassThru -WindowStyle Hidden
    Write-Host "Server PID: $($serverProc.Id)"
    
    # Wait for server to be ready
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 2
        try {
            $health = Invoke-WebRequest -Uri "http://localhost:$Port/health" -TimeoutSec 2 -ErrorAction Stop
            $ready = $true
            break
        } catch { }
    }
    if (-not $ready) {
        Write-Error "llama-server did not become ready within 60 seconds"
        Stop-Process -Id $serverProc.Id -Force -ErrorAction SilentlyContinue
        exit 1
    }
    Write-Host "llama-server ready!"
}

# Run the scan
Write-Host "`nRunning malspark scan on: $Model"
& $malspark scan $Model --output "scan_output.json" --report "scan_report.md"

$exitCode = $LASTEXITCODE
Write-Host "`nScan completed with exit code: $exitCode"

# Cleanup server if we started it
if ($serverProc) {
    Write-Host "Stopping llama-server (PID: $($serverProc.Id))..."
    Stop-Process -Id $serverProc.Id -Force -ErrorAction SilentlyContinue
}

exit $exitCode