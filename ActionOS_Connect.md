# ActionOS Connect

## Run the local demo

Install backend/requirements.txt in a virtual environment. From the project root run:

    python -m backend.src.connect 192.168.0.5

Replace the IP with the host's private Wi-Fi IPv4 address. One process runs the mobile portal on HTTPS port 8443 and the local backend at http://127.0.0.1:8765. Use one worker. On Windows the protected store uses current-user DPAPI. On Linux supply ACTIONOS_VAULT_KEY as a persistent Fernet key through a private service environment before startup.

1. Open http://127.0.0.1:8765/panel/ on the host. Tap Connect. The QR contains only the portal URL. Run display/generate.py and rebuild the P4 when the IP changes. Reserve its DHCP address for a stable deployment.
2. Scan from the same trusted network. Verify the self-signed certificate SHA-256 against backend/.connect/pair.txt before entering the pairing code from that file. If your phone cannot verify the fingerprint, use a trusted certificate before entering credentials. The certificate and code change on restart. A new pairing replaces the previous session. Lock ends the session. Restrict host access to the local account and keep .connect private.
3. Save an API key, or register a custom Streamable HTTP MCP endpoint and optional bearer token. Provider keys override backend/.env. Removing an override restores any configured environment fallback. The news and LinkedIn adapters use the saved Tavily, Firecrawl and LinkedIn credentials. Registration does not contact custom servers.
4. Use Ctrl+C to stop a foreground run. For an unattended deployment, use a trusted TLS certificate, a supervised service and host firewall rules scoped to trusted devices.

## Voice and display

ReSpeaker Lite detects Alexa locally. Run the USB bridges from the [main setup guide](README.md#hardware-setup). The ReSpeaker bridge sends a mono PCM16 16 kHz WAV to the local POST /voice/audio endpoint with a bearer device token. It reads ACTIONOS_DEVICE_TOKEN or the generated backend/.connect/device.txt file. Use the same value for the server and the bridge.

The backend returns intent, spoken_response and audio_base64. The browser and P4 follow GET /screen. For a text-only test, POST a JSON object with a text field to /screen. A news or LinkedIn command can trigger live research and provider charges.

The phone portal manages credentials. Review and approve LinkedIn posts on the host browser panel or P4. Approval publishes publicly. The browser renders the full Unicode draft. Zomato menu search is live and checkout is simulated. Custom MCP entries remain inactive.
