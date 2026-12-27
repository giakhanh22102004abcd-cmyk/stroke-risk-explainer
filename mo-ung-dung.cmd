@echo off
rem Bam dup tep nay de mo ung dung voi du lieu mau. Lan dau can mang de tai thu vien, mat vai phut; cac lan sau mo ngay.
setlocal
cd /d "%~dp0"
title Stroke Risk Explainer

".venv\Scripts\python.exe" -c "import fastapi, uvicorn, lightgbm, stroke_advisor" >nul 2>&1 && goto open
if exist ".venv\Scripts\python.exe" goto install

set "PY="
for %%V in (3.13 3.12 3.11 3.10) do if not defined PY py -%%V -c "pass" >nul 2>&1 && set "PY=py -%%V"
if not defined PY python -c "import sys; sys.exit(not (3, 10) <= sys.version_info[:2] <= (3, 13))" >nul 2>&1 && set "PY=python"
if not defined PY goto nopython
%PY% -m venv .venv || goto failed

:install
echo.
echo  Lan dau: dang tai thu vien, mat vai phut. Dung dong cua so nay.
echo.
call run.cmd setup web || goto failed

:open
echo.
echo  Trinh duyet se tu mo. Dong cua so nay la tat ung dung.
echo.
if defined CI (call run.cmd app --demo) else (call run.cmd app --demo --open)
if errorlevel 1 goto failed
exit /b 0

:nopython
echo.
echo  May nay chua co Python 3.10 den 3.13.
echo  1. Mo trang https://www.python.org/downloads/ va tai Python 3.13.
echo  2. Luc cai, danh dau o "Add python.exe to PATH".
echo  3. Bam dup lai tep nay.
echo.
if not defined CI pause
exit /b 1

:failed
echo.
echo  Chua mo duoc. Hay chup lai man hinh nay de nho nguoi giup.
echo.
if not defined CI pause
exit /b 1
