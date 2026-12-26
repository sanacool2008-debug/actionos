param([string]$Port = "COM8")
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    foreach ($file in 'bootloader.bin','partition-table.bin','actionos_s3_voice.bin') {
        if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing $file" }
    }
    python -m esptool --chip esp32s3 --port $Port --baud 921600 write-flash 0x0 bootloader.bin 0x8000 partition-table.bin 0x10000 actionos_s3_voice.bin
    if ($LASTEXITCODE -ne 0) { throw "ESP32-S3 flashing failed" }
} finally {
    Pop-Location
}
