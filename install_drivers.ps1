# Auto Rotate - Install USB serial driver for D1 Mini (CH340/CH341)
# Run as Administrator to install. Or this script opens the driver page for manual install.

param(
    [switch]$Silent
)

$WchDriverPage = "https://www.wch.cn/downloads/CH341SER_EXE.html"
$DriverExeName = "CH341SER.EXE"

# If CH341SER.EXE is in the same folder as this script, run it (elevated)
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$localDriver = Join-Path $scriptDir $DriverExeName

if (Test-Path $localDriver) {
    Write-Host "Running CH340 driver installer..."
    try {
        Start-Process -FilePath $localDriver -ArgumentList "/silent" -Wait -Verb RunAs -ErrorAction Stop
        Write-Host "Driver installer finished."
        exit 0
    } catch {
        Start-Process -FilePath $localDriver -Verb RunAs -Wait
    }
} else {
    Write-Host "CH340 driver not bundled. Opening official download page..."
    Write-Host "Download and run CH341SER.EXE from: $WchDriverPage"
    Start-Process $WchDriverPage
    if (-not $Silent) {
        Read-Host "Press Enter after you have installed the driver"
    }
}
