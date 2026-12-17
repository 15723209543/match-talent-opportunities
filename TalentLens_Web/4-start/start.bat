@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."

echo.
echo ==============================================
echo   TalentLens 双向人岗匹配与人才评价分析系统
echo ==============================================
echo.

where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
    if not errorlevel 1 (
        py -3 "3-back\server.py"
        goto end
    )
)

where python >nul 2>nul
if not errorlevel 1 (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
    if not errorlevel 1 (
        python "3-back\server.py"
        goto end
    )
)

echo 未找到 Python 3.10 或更高版本。
echo 请安装 Python 3.10+，并勾选 Add Python to PATH。
echo.
pause

:end
endlocal
