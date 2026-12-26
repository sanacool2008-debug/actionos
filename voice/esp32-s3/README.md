# ActionOS ReSpeaker Lite (XIAO ESP32-S3)

This port keeps the EdgeFSC pinout, 16 kHz right-channel wake input, USR button (GPIO3), command recording, LED feedback, playback and NVS token. The Edge Impulse classifier runs on the S3. The original model partition remains reserved for compatibility and is unused. Do not flash srmodels.bin.

## Manual build

1. Keep the root Sarvam ZIP (including #1 in its name), voice/esp32-s3 and .github/workflows/build_actionos_s3.yml together. The extracted ei directory is ignored. For local ESP-IDF v5.5 builds run python prepare_model.py from this directory first.
2. Public builds run on push or manual dispatch with Wi-Fi disabled to avoid distributing credentials. For connected builds in a private repository configure EDGE_FSC_WIFI_SSID, EDGE_FSC_WIFI_PASSWORD and EDGE_FSC_BACKEND_BASE_URL as Actions secrets. Use the reachable server origin without a trailing slash. The backend must accept POST /voice/audio with file_name, confirmed and audio_base64 and return audio_base64 for WAV playback. The existing bearer token is read from NVS.
3. Once the workflow is on the default branch, run Actions > ActionOS ReSpeaker Lite > Run workflow. Download actionos-respeaker-s3 within one day. Keep access restricted because the firmware embeds Wi-Fi credentials.
4. Extract the artifact, close serial monitors, verify the port and run .\flash.ps1 -Port COM8 from PowerShell with Python and esptool 5 installed. This writes the bootloader, partition table and application without a full-chip erase.

## Hardware check

Monitor at 115200 baud. Wait for "Sarvam ready" and the green LED, then allow one second for classifier warm-up. Say the phrase used for the sarvam training class, wait for the LED blink and speak a command. Confirm the detection score, backend request and speaker playback. Repeat with GPIO3 and test background conversation for false triggers. The initial 0.85 cutoff in main/wake.cpp needs room testing. A 1.2 second cooldown follows each command before new wake audio accumulates.
