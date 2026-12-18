$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    dotnet build LinkStudio.csproj -c Release
    if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
    $lib = Join-Path ((dotnet nuget locals global-packages --list) -replace '^global-packages: ', '').Trim() 'microsoft.web.webview2\1.0.4402.50'
    $dir = 'bin\Release\net48'
    $files = 'LinkStudio.exe','LinkStudio.exe.config','Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.WinForms.dll','WebView2Loader.dll' | ForEach-Object { Join-Path $dir $_ }
    $files += (Join-Path $lib 'LICENSE.txt'),(Join-Path $lib 'NOTICE.txt')
    Compress-Archive -LiteralPath $files -DestinationPath 'LinkStudio-Windows.zip' -Force
} finally {
    Pop-Location
}
