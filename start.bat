@echo off
REM ==============================================================================
REM Startskript fuer Kamera-Maus (Windows)
REM
REM - prueft, ob die virtuelle Umgebung (.venv) existiert (sonst anlegen)
REM - installiert bei Bedarf die Abhaengigkeiten (pip install -e .)
REM - startet das Programm (src\main.py)
REM
REM Optionen:
REM   --reinstall   Abhaengigkeiten neu installieren, auch wenn schon vorhanden
REM ==============================================================================

setlocal
cd /d "%~dp0"

set "VENV_DIR=.venv"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"
set "DEPS_MARKER=%VENV_DIR%\.deps_installed"
set "REINSTALL="

REM Argumente auswerten
:parse_args
if "%~1"=="" goto args_done
if /i "%~1"=="--reinstall" set "REINSTALL=1"
shift
goto parse_args
:args_done

REM Python-Befehl bestimmen
where python >nul 2>nul
if errorlevel 1 (
    echo Fehler: Kein Python gefunden. Bitte Python 3 installieren und dabei
    echo "Add python.exe to PATH" aktivieren.
    pause
    exit /b 1
)

REM Virtuelle Umgebung anlegen, falls nicht vorhanden (oder defekt)
if not exist "%VENV_PY%" (
    echo Virtual Environment nicht gefunden - lege "%VENV_DIR%" an ...
    python -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo Fehler: venv konnte nicht erstellt werden.
        pause
        exit /b 1
    )
    echo Virtual Environment erstellt.
)

REM Abhaengigkeiten installieren, falls noch nicht geschehen (oder per --reinstall erzwungen)
if not exist "%DEPS_MARKER%" goto install_deps
if defined REINSTALL goto install_deps
goto run_program

:install_deps
echo Installiere Abhaengigkeiten ...
"%VENV_PY%" -m pip install --upgrade pip
"%VENV_PY%" -m pip install -e .
if errorlevel 1 (
    echo Fehler: Abhaengigkeiten konnten nicht installiert werden.
    pause
    exit /b 1
)
type nul > "%DEPS_MARKER%"
echo Abhaengigkeiten installiert.

:run_program
REM Programm starten
"%VENV_PY%" src\main.py
if errorlevel 1 (
    echo.
    echo Das Programm wurde mit einem Fehler beendet.
)
pause
endlocal
