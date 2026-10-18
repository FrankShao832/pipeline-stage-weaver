@echo off
rem Stage Weaver Windows shell - delegates to the cross-platform launcher.
rem "start" + pythonw: no console window; edit the path when installing.
set "LAUNCHER=C:\path\to\stage_weaver\launcher\launch.py"
if not exist "%LAUNCHER%" set "LAUNCHER=%~dp0..\launch.py"
start "Stage Weaver" /b pythonw "%LAUNCHER%" %*
