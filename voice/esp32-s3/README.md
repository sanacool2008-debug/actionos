# ActionOS ReSpeaker Lite (XIAO ESP32-S3)

Push builds and default manual builds run the offline Sarvam v5 test. Wi-Fi, USR command recording, uploads and playback stay off. For a local full build disable EDGE_FSC_WAKE_ONLY in menuconfig.

## Manual build

1. Keep the root Sarvam ZIP (including #1 in its name), voice/esp32-s3 and .github/workflows/build_actionos_s3.yml together. The extracted ei directory is ignored. For local ESP-IDF v5.5 builds run python prepare_model.py from this directory first.
2. Run Actions > ActionOS ReSpeaker Lite with connected unchecked. Download actionos-respeaker-s3 within one day. For full firmware select connected in a private repository with EDGE_FSC_WIFI_SSID, EDGE_FSC_WIFI_PASSWORD and EDGE_FSC_BACKEND_BASE_URL configured as secrets. Keep that artifact private because it embeds credentials.
3. Extract the artifact, close serial monitors, verify the port and run .\flash.ps1 -Port COM8 from PowerShell with Python and esptool 5 installed. This writes the bootloader, partition table and application without a full-chip erase.

## Hardware check

Monitor at 115200 baud. Green means listening. Wait for scores after one second, then say the trained phrase. Scores update every 250 ms. Sarvam must reach 0.70 and beat both noise and quiet. Blue indicates a hit and returns to green after 1.2 seconds below threshold. Red indicates an incomplete I2S read. Test silence and unrelated speech too.
