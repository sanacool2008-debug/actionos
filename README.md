# ActionOS

ActionOS is a voice-controlled smart display for English and Tamil. Speak a request to the ReSpeaker Lite or use the browser microphone. Aparna speaks the answer while the ESP32-P4 touchscreen and browser show the details.

| Try saying | What happens |
| --- | --- |
| "Find masala dosa on Zomato" | See nearby dishes, restaurants, prices and delivery estimates. Checkout and payment are simulated. |
| "Tell me the latest news about robotics" | Tavily searches recent reporting. Aparna summarizes it in two or three sentences. The display shows a longer briefing and the browser includes source links. |
| "Create a LinkedIn post about voice AI in India" | Firecrawl researches the spoken topic. Sarvam drafts a post for review. Choose **Discard** or **Approve & publish**. |

**Approving a LinkedIn draft publishes it publicly to the configured account.** Voice alone cannot approve it. The P4 omits emojis and other unsupported characters from its preview. Review the exact post in the browser before approving if those characters matter. Each draft can be approved once. If publication is unconfirmed, check LinkedIn before trying again.

## Quick start on Windows

Use Python 3.11 or newer. Run these commands in PowerShell from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
```

Edit `backend/.env` using the [example file](backend/.env.example) as a guide. Add only the values needed for your demo. Enter tokens without the Bearer prefix.

| Variable | Purpose |
| --- | --- |
| `SARVAM_API_KEY` | Speech recognition, intent planning, writing and Aparna speech synthesis |
| `ZOMATO_ACCESS_TOKEN` | Live Zomato MCP search using a saved delivery address |
| `ZOMATO_ADDRESS_ID` | Optional preferred saved address |
| `TAVILY_API_KEY` | Live news search |
| `FIRECRAWL_API_KEY` | Web research for LinkedIn drafts |
| `LINKEDIN_ACCESS_TOKEN` | Authorization to publish to the member account |
| `LINKEDIN_AUTHOR_URN` | Member identifier in the form `urn:li:person:<id>`. If omitted, the backend requests the member ID from LinkedIn userinfo. |
| `SWIGGY_ACCESS_TOKEN` | Optional Swiggy MCP search through the API |

Run `ipconfig` and replace the example address below with your computer's private Wi-Fi IPv4 address.

```powershell
.\.venv\Scripts\python.exe -m backend.src.connect 192.168.0.10
```

Open the [live panel](http://127.0.0.1:8765/panel/) and [voice lab](http://127.0.0.1:8765/voice) in separate tabs. Allow microphone access and record one of the example commands. The browser works without either board. The root URL serves a separate prototype.

- [API explorer](http://127.0.0.1:8765/docs) lists the local routes. [Health](http://127.0.0.1:8765/health) reports server status and selected configuration flags. A configured key can still be expired.
- [ActionOS Connect](ActionOS_Connect.md) explains phone pairing and provider overrides. Keep the main API on loopback and use a single worker. The panel, voice routes and approval flow share one in-memory session.
- Restart Connect after changing environment variables or network address. Keep `backend/.env`, `backend/.connect/` and the generated `display/setup.js` private.

## Planned deployment on Arduino UNO Q

The plan is to move the **Python backend** from the Windows PC to the Linux side of an Arduino UNO Q. This deployment has not yet been tested on the UNO Q.

The UNO Q would run FastAPI, ActionOS Connect, the LangGraph workflow and the USB bridge processes. The ReSpeaker Lite would continue to handle wake detection, recording and playback. The ESP32-P4 would continue to render the display and collect approval decisions. Speech, web search and publishing would still use the configured online providers.

Before retiring the PC, verify these steps on the board.

1. Install the backend dependencies in a Linux virtual environment and verify the Python packages on the board.
2. Configure the provider credentials and a persistent, private Fernet key in `ACTIONOS_VAULT_KEY` for the Linux credential store. Pair the phone again on the new host.
3. Verify power and USB connectivity for both devices. Map each board to its stable Linux serial device path and grant the bridge processes access.
4. Start one backend worker and the two bridges. Test wake detection, a complete news reply, Zomato search, and LinkedIn draft review and discard. Restart the board and confirm the services recover before enabling unattended operation.

## Hardware setup

The tested setup uses a ReSpeaker Lite ESP32-S3 and a 1024 x 600 ESP32-P4 JD9165 touchscreen. The Python host runs the backend and two USB bridges. COM7 and COM8 are examples. Check the board identities before starting the bridges.

```powershell
.\.venv\Scripts\python.exe -m serial.tools.list_ports -v
.\.venv\Scripts\python.exe -m backend.prepare_replies
```

Preparing cached Aparna recovery audio uses Sarvam. The ReSpeaker bridge checks the USB serial number in [respeaker_bridge.py](backend/respeaker_bridge.py). For a different board, set the check to its verified serial number. With Connect running, start each bridge in a separate terminal.

```powershell
.\.venv\Scripts\python.exe -u backend/panel_bridge.py COM7
```

```powershell
.\.venv\Scripts\python.exe -u backend/respeaker_bridge.py COM8 --commands --playback
```

Say **Alexa**, then speak your request. Wake detection runs on the S3. A command can capture up to six seconds and the reply can play for up to 30 seconds. The display bridge sends screen updates over USB and forwards touchscreen decisions to the backend.

| Firmware | Build workflow | Project |
| --- | --- | --- |
| ESP32-P4 display | [Display build](.github/workflows/display.yml), ESP-IDF 5.4 | [Display instructions](display/README.md) |
| ESP32-S3 ReSpeaker | [Voice build](.github/workflows/respeaker.yml), ESP-IDF 5.5 | [ReSpeaker sources](respeaker/) |

The workflows also support manual runs. Select the revision you want to build. Use the artifact for the correct board and check its partition layout before flashing. A first S3 installation needs the wake-word model partition. Stop the corresponding USB bridge before flashing and restart it afterward.

## How a request moves through ActionOS

1. [Voice input](backend/src/speaker.py) sends the captured speech to Sarvam and interprets the transcript.
2. [Food search](backend/src/food_panel.py) runs the LangGraph food workflow. [Research](backend/src/research.py) uses Tavily for news or Firecrawl for LinkedIn. The spoken topic is the input. No Google Sheet is required.
3. [Panel state](backend/src/panel.py) updates the browser and the [USB bridge](backend/panel_bridge.py). News uses a detailed display briefing and a separate spoken summary.
4. LinkedIn drafts are limited to 1,500 characters and include three to six emojis. Approval sends the reviewed text to LinkedIn. A loader stays visible while the request is pending.

## Tests and troubleshooting

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend -v
```

The suite uses mocked provider calls for publishing. To exercise the local sample menu with the server running, use the following request.

```powershell
$body = @{provider='demo'; text='dosa'; latitude=12.9763; longitude=77.5929} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/food/search -ContentType application/json -Body $body
```

| Symptom | Check |
| --- | --- |
| The voice responds but the display is stale | Compare [screen state](http://127.0.0.1:8765/screen) with the panel bridge log. Look for `P4 confirmed display` after a news or LinkedIn update. |
| No spoken reply | Check the ReSpeaker log for `READY`, a wake event, captured PCM and `PLAYED`. Confirm the backend has internet access and the correct device token. |
| A provider stops working | Check the key, account permissions and saved Connect overrides. Restart the backend after editing `backend/.env`. |
| A long draft fails to display | Check both the bridge version and the P4 firmware. Older firmware accepts only 650 characters. |
