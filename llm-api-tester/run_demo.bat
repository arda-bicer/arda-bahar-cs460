@echo off
REM One-command end-to-end demo (Windows).
cd /d "%~dp0"
python -m experiments.run_experiment
echo.
echo Open experiments\out\metrics.md and experiments\out\report.md
