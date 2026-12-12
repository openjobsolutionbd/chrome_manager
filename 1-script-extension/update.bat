@echo off
rem update.bat - double-click to bring this folder up to date from the GitHub repo.
rem Put it NEXT TO launcher.py (the folder that contains the "extension" folder).
rem It keeps its own copy of the repo in the sub-folder "_repo" and copies the new files from there.
setlocal
cd /d "%~dp0"
title Update Claude Limit Closer
set "REPO=https://github.com/openjobsolutionbd/chrome_manager.git"
set "CLONE=%~dp0_repo"

echo.
echo === Update from GitHub ===
echo Please close launcher.py (the launcher window) before updating.
echo.

where git >nul 2>nul
if errorlevel 1 goto nogit

if exist "%CLONE%\.git" goto pull
echo First time: downloading the repository. A browser window may open - log in to GitHub there.
git clone --depth 1 %REPO% "%CLONE%"
if errorlevel 1 goto fail
goto copyfiles

:pull
git -C "%CLONE%" fetch --depth 1 origin main
if errorlevel 1 goto fail
git -C "%CLONE%" reset --hard origin/main
if errorlevel 1 goto fail

:copyfiles
set "SRC=%CLONE%\1-script-extension"
if not exist "%SRC%\extension\manifest.json" goto missing

robocopy "%SRC%\extension" "%~dp0extension" /E /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto fail
echo Extension folder updated. The extension reloads itself within a minute.

if not exist "%~dp0launcher.py" goto nolauncher
copy /Y "%SRC%\launcher.py" "%~dp0launcher.py" >nul
if errorlevel 1 goto fail
copy /Y "%SRC%\launcher.bat" "%~dp0launcher.bat" >nul
if errorlevel 1 goto fail
echo launcher.py and launcher.bat updated.
goto done

:nolauncher
echo launcher.py was not found next to update.bat, so only the extension folder was updated.

:done
echo.
echo Version of the extension now in "%~dp0extension":
findstr /C:"version" "%~dp0extension\manifest.json"
echo.
echo Finished. (If update.bat itself ever changes, copy the new one from the repo by hand.)
pause
exit /b 0

:nogit
echo Git is not installed. Install it once: open the Start menu, type cmd, press Enter, and run:
echo     winget install --id Git.Git -e
echo Then close that window and double-click update.bat again.
pause
exit /b 1

:missing
echo The files were not found in the downloaded repository: %SRC%
pause
exit /b 1

:fail
echo.
echo Something went wrong (see the lines above). Tell Claude what the lines say.
pause
exit /b 1
