@echo off
rem Stroke Risk Explainer - mot lenh cho moi viec, khong can kich hoat moi truong ao.
rem
rem   run setup              tao .venv va cai thu vien (chi can mot lan)
rem   run check              kiem tra moi truong
rem   run app                mo ung dung web
rem   run predict --sample 2 uoc tinh nguy co cho mot ho so
rem   run score ho_so.csv    cham diem mot tep nhieu ho so
rem   run chat --smoke       chay thu tro ly AI voi API that (can khoa trong .env, co tinh phi)
rem   run --help             xem tat ca cac lenh
setlocal
set "ROOT=%~dp0"
set "PY=%ROOT%.venv\Scripts\python.exe"

if /i "%~1"=="setup" goto setup
if not exist "%PY%" (
    echo [run] Chua co moi truong .venv. Hay chay:  run setup
    exit /b 1
)
"%PY%" -m stroke_advisor %*
exit /b %errorlevel%

:setup
pushd "%ROOT%"
if not exist "%PY%" (
    echo [run] Tao moi truong ao .venv ...
    python -m venv .venv || (popd & exit /b 1)
)
echo [run] Cai dat thu vien ...
"%PY%" -m pip install -r requirements.txt || (popd & exit /b 1)
popd
echo [run] Xong. Thu:  run check
exit /b 0
