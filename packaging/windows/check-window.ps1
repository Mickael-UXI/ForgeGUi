# Start the installed app like a double click, look at its window, close it, and see that nothing stays behind.
param([string]$Program, [string]$Picture)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$env:FORGE_HOME = Join-Path $env:RUNNER_TEMP "window home"

$app = Start-Process $Program -PassThru
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep 1
    $app.Refresh()
    if ($app.HasExited) { throw "The app ended by itself with code $($app.ExitCode)" }
    if ($app.MainWindowTitle) { break }
}
Start-Sleep 12
$app.Refresh()
$bounds = [System.Windows.Forms.SystemInformation]::VirtualScreen
$image = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
[System.Drawing.Graphics]::FromImage($image).CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
$image.Save($Picture, [System.Drawing.Imaging.ImageFormat]::Png)

$engine = Get-CimInstance Win32_Process -Filter "ParentProcessId=$($app.Id)" | Select-Object -ExpandProperty Name
Write-Host "Window: '$($app.MainWindowTitle)', child processes: $engine"
Get-Content (Join-Path $env:FORGE_HOME "logs\forge-studio.log") -ErrorAction SilentlyContinue | Select-Object -Last 20
if ($app.MainWindowTitle -ne "Forge Studio") { throw "The window did not open" }
if ($engine -notcontains "msedgewebview2.exe") { throw "The window has no web view" }

if (-not $app.CloseMainWindow()) { throw "The window cannot be closed" }
if (-not $app.WaitForExit(30000)) { throw "The app still runs after its window was closed" }
if ($app.ExitCode -ne 0) { throw "The app ended with code $($app.ExitCode)" }
Write-Host "Closed with code 0"
