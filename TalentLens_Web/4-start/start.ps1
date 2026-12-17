$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

Write-Host ""
Write-Host "TalentLens 双向人岗匹配与人才评价分析系统"
Write-Host ""

$PythonLauncher = Get-Command py -ErrorAction SilentlyContinue

if ($PythonLauncher) {
    & py -3 "3-back/server.py"
    exit $LASTEXITCODE
}

$PythonCommand = Get-Command python -ErrorAction SilentlyContinue

if ($PythonCommand) {
    & python "3-back/server.py"
    exit $LASTEXITCODE
}

Write-Host "未找到 Python 3.10+，请先安装 Python。"
Read-Host "按回车键退出"
