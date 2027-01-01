@echo off
where py >nul 2>&1
if errorlevel 1 goto python
py -3 "%USERPROFILE%\.agents\skills\lean-task\scripts\dashboard.py" %*
exit /b %errorlevel%
:python
python "%USERPROFILE%\.agents\skills\lean-task\scripts\dashboard.py" %*
if errorlevel 1 pause
