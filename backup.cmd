@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where git.exe >nul 2>&1
if errorlevel 1 (
  winget install --id Git.Git -e --source winget --accept-source-agreements --accept-package-agreements || exit /b 1
)
where gh.exe >nul 2>&1
if errorlevel 1 (
  winget install --id GitHub.cli -e --source winget --accept-source-agreements --accept-package-agreements || exit /b 1
)
set "PATH=%PATH%;%ProgramFiles%\Git\cmd;%ProgramFiles%\GitHub CLI;%LocalAppData%\Programs\Git\cmd"
where git.exe || exit /b 1
where gh.exe || exit /b 1
gh auth status --hostname github.com >nul 2>&1
if errorlevel 1 (
  gh auth login --hostname github.com --git-protocol https --web || exit /b 1
)
gh auth setup-git --hostname github.com || exit /b 1
if not exist .git git init -b main
if not exist .git exit /b 1
git branch --show-current | findstr /x main >nul || exit /b 1
git add -- app.py campaigns.py LinkStudio.cs LinkStudio.csproj LinkStudio-Windows.zip build-windows.ps1 tenping.js rates-content.js rates-worker.js manifest.json requirements.txt README.md .gitignore backup.cmd test_app.py || exit /b 1
git diff --cached --quiet
if errorlevel 1 (
  git -c user.name="Link Studio" -c user.email="link-studio@users.noreply.github.com" commit -m "Update CPA bridge MVP" -- app.py campaigns.py LinkStudio.cs LinkStudio.csproj LinkStudio-Windows.zip build-windows.ps1 tenping.js rates-content.js rates-worker.js manifest.json requirements.txt README.md .gitignore backup.cmd test_app.py || exit /b 1
)
git remote get-url origin >nul 2>&1
if errorlevel 1 (
  gh repo create ai-db-studio-%RANDOM% --public --source=. --remote=origin --push || exit /b 1
) else (
  git push -u origin main || exit /b 1
)
git remote get-url origin
