@echo off
rem Windows shim: put this folder on PATH, then run `callrules ...` from cmd or PowerShell.
where py >nul 2>nul && (py -3 "%~dp0callrules" %*) || (python "%~dp0callrules" %*)
