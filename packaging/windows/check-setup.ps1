# Open the installer like a double click, take a picture of its first page, and close it again.
param([string]$Setup, [string]$Picture)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms, System.Drawing

Start-Process $Setup "/LANG=ptbr"
$name = [System.IO.Path]::GetFileNameWithoutExtension($Setup)
$window = $null
for ($i = 0; $i -lt 60 -and -not $window; $i++) {
    Start-Sleep 1
    $window = Get-Process "$name*" -ErrorAction SilentlyContinue | Where-Object MainWindowTitle
}
Start-Sleep 2
$bounds = [System.Windows.Forms.SystemInformation]::VirtualScreen
$image = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
[System.Drawing.Graphics]::FromImage($image).CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
$image.Save($Picture, [System.Drawing.Imaging.ImageFormat]::Png)
$title = $window.MainWindowTitle
Get-Process "$name*" -ErrorAction SilentlyContinue | Stop-Process -Force
if ($title -notlike "*Forge Studio*") { throw "The installer did not open: '$title'" }
Write-Host "Window: '$title'"
