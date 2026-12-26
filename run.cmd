@echo off
rem Stroke Risk Explainer - mot lenh cho moi viec, khong can kich hoat moi truong ao.
rem
rem   run setup web          tao .venv va cai du thu vien de chay ung dung (chi can mot lan)
rem   run setup              nhu tren, them thu vien de huan luyen lai va kiem thu (nang hon nhieu)
rem   run app --demo         mo ung dung voi du lieu thu
rem   run app                mo ung dung voi du lieu that
rem   run score ds.xlsx --slots 20   cham ca danh sach, chon 20 nguoi moi kham truoc
rem   run predict --sample 2 uoc tinh nguy co cho mot ho so
rem   run goal               muc tieu cua du an, bay tieu chi va ket qua
rem   run verify             tinh lai cac con so da cong bo
rem   run check              kiem tra moi truong
rem   run chat --smoke       chay thu tro ly AI voi API that (can khoa trong .env, co tinh phi)
rem   run --help             xem tat ca cac lenh
setlocal
set "ROOT=%~dp0"
set "PY=%ROOT%.venv\Scripts\python.exe"

if /i "%~1"=="setup" goto setup
if not exist "%PY%" (
    echo [run] Chua co moi truong .venv. Hay chay:  run setup web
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
set "WHAT=-r requirements.txt"
if /i "%~2"=="web" set "WHAT=-e .[web]"
echo [run] Cai dat thu vien ...
"%PY%" -m pip install %WHAT% || (popd & exit /b 1)
popd
echo [run] Xong. Thu:  run app --demo
exit /b 0
