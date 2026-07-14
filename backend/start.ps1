# 启动网球教练服务（默认 8002）
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\uvicorn.exe")) {
    Write-Host "正在安装依赖..."
    python -m venv .venv
    .\.venv\Scripts\pip install -r requirements.txt -q
}

Write-Host "检查离线模型（首次需联网）..."
.\.venv\Scripts\python scripts\download_models.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "警告: 模型未就绪，分析需联网下载。可稍后运行: python scripts\download_models.py"
}

$port = 8002
Write-Host ""
Write-Host "启动服务: http://127.0.0.1:$port"
Write-Host "手机同 WiFi 访问: http://<本机IP>:$port"
Write-Host "离线说明: 模型下载后无需互联网，见 docs/OFFLINE.md"
Write-Host ""
.\.venv\Scripts\uvicorn app.main:app --reload --host 0.0.0.0 --port $port