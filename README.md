# ActionOS

[Watch or download the Sarvam AI Hackathon demo](https://media.githubusercontent.com/media/sanacool2008-debug/actionos/refs/heads/main/docs/demo/Sarvam%20AI%20Hackathon%20Demo.mp4) · [Try the browser demo](https://actionos-guest-demo.onrender.com/) · [Explainer source](film/)

The full hardware demonstration is stored with Git LFS. Use `GIT_LFS_SKIP_SMUDGE=1` when cloning if you only need the code.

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

## Aparna conversation memory

The browser voice lab and paired ReSpeaker share one device history. Wake Aparna for
each turn. Try “How could AI change Salesforce development?”, then “Find the latest
news on that” or “Turn that into a LinkedIn post”. Say “Make it shorter” to revise
the last saved draft. Review each revision on the display. Voice cannot publish or pay.

A new session starts after 15 minutes of inactivity or when you say “Start a new
conversation”. Say “What did we discuss last time?” to resume a topic. “Forget our
last conversation” removes the newest saved session. “Clear your memory” removes
all sessions. Use these English control phrases as standalone requests.

SQLite keeps the latest three sessions, including transcripts, replies, facts and
drafts, in plaintext in `backend/data/aparna_memory.db`. Everyone using the device
shares this history. Avoid speaking secrets. Sarvam receives the latest ten exchanges,
session summaries, selected facts and the last saved draft for context. Search
providers receive the resolved query. Clearing local history cannot erase provider data.

For UNO Q set `APARNA_MEMORY_PATH` to a file in a private, writable, persistent Linux
directory outside the application deployment, for example
`/home/arduino/.local/share/aparna/memory.db` if the service runs as that user.
Keep the same path across restarts. No separate database server is required.
Verify recall after a reboot and check the paired speaker and display before deployment.

## Planned deployment on Arduino UNO Q

The plan is to move the **Python backend** from the Windows PC to the Linux side of an Arduino UNO Q. This deployment has not yet been tested on the UNO Q.

The UNO Q would run FastAPI, ActionOS Connect, the LangGraph workflow and the USB bridge processes. The ReSpeaker Lite would continue to handle wake detection, recording and playback. The ESP32-P4 would continue to render the display and collect approval decisions. Speech, web search and publishing would still use the configured online providers.

Before retiring the PC, verify these steps on the board.

1. Install the backend dependencies in a Linux virtual environment and verify the Python packages on the board.
2. Configure the provider credentials and a persistent, private Fernet key in `ACTIONOS_VAULT_KEY` for the Linux credential store. Pair the phone again on the new host.
3. Verify power and USB connectivity for both devices. Map each board to its stable Linux serial device path and grant the bridge processes access.
4. Start one backend worker and the two bridges. Test wake detection, a complete news reply, Zomato search, and LinkedIn draft review and discard. Restart the board and confirm the services recover before enabling unattended operation.

## Planned feature: offline music

Replace the **History** tile with **Music**. Start with five MP3 files from the user's local library. Test playback on Windows first, then move the files and Python backend to the Arduino UNO Q. This feature is still in planning.

1. **Library and player.** Keep the music files outside Git. Read the song title, artist, duration and available album artwork from each file. Test VLC or mpv for full-track playback.
2. **Local controls.** Build a lightweight Python MCP server with `list_songs`, `play_song`, `pause_music`, `resume_music`, `next_song`, `previous_song`, `set_volume` and `stop_music`. Share playback state between voice and touch controls.
3. **Touchscreen.** Show a scrollable song list, artwork, the current title and artist, progress, transport controls and volume on the ESP32-P4. Playback and touch controls should work without internet or a subscription.
4. **Voice.** Support requests such as “Alexa, play music,” “Alexa, play the next song,” and “Alexa, பாட்டு போடு.” Sarvam voice recognition still requires internet access. Lower the music while Aparna responds, then restore the previous volume.
5. **Audio output.** Test a USB audio adapter and powered speaker on the UNO Q for full-length tracks. Keep the ReSpeaker available for wake detection and voice replies, which currently have a 30-second playback limit.

**First milestone:** Play one full song on Windows with the internet disconnected. Then verify all five tracks, touchscreen controls and playback progress before testing online voice commands and migrating to the UNO Q.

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
