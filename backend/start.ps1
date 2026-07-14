# 启动网球教练服务（默认 8001，避免与占用 8000 的其他程序冲突）
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\uvicorn.exe")) {
    Write-Host "正在安装依赖..."
    python -m venv .venv
    .\.venv\Scripts\pip install -r requirements.txt -q
}

$port = 8002
Write-Host "启动服务: http://127.0.0.1:$port"
Write-Host "手机同 WiFi 访问: http://<本机IP>:$port"
.\.venv\Scripts\uvicorn app.main:app --reload --host 0.0.0.0 --port $port
