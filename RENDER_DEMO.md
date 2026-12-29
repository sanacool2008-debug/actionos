# ActionOS guest demo

The Render service uses `backend.src.demo:app` and serves the browser and API from the same origin. Use one worker and one instance. Leave the UNO Q on its existing device branch and start command.

## Deploy

1. In the [Render dashboard](https://dashboard.render.com/), choose **New → Blueprint**. Connect the ActionOS GitHub repository and select **demo/render** as the Blueprint branch. The file is `render.yaml` at the repository root.
2. Review the free web service and enter dedicated demo credentials as secret environment variables. Do not copy the device's `.env`, vault, pairing files, tokens or memory database.
3. Apply the Blueprint. Check that `/health` returns `{"status":"running"}`. Open the HTTPS root URL to start a guest session. For microphone support, use Chrome or Edge and allow recording.

| Render variable | Used for |
| --- | --- |
| `DEMO_SARVAM_API_KEY` | Speech recognition, decisions, chat, speech synthesis and recipes |
| `DEMO_TAVILY_API_KEY` | News search |
| `DEMO_FIRECRAWL_API_KEY` | LinkedIn research and web-backed answers |
| `DEMO_GOOGLE_MAPS_API_KEY` | Routes, static maps and nearby attractions from a fixed origin in central Madurai |

Zomato and LinkedIn account tokens are never required. Food search uses a sample menu. Checkout, payment and LinkedIn publication have no external side effects. The app sends requests to the listed providers for live functions. Set spending limits with each provider.

## Operational limits

* One browser cookie identifies a guest for 30 minutes. Tabs in the same browser profile share the guest. Use separate browser profiles to demonstrate isolation. The cart and checkout history belong to the tab.
* Screens, cached articles and map images live in memory. Temporary SQLite conversation files are removed on session expiry during health checks or requests. A restart resets sessions and usage counters. No persistent disk is needed.
* Up to 150 concurrent guest sessions. `DEMO_ACTION_LIMIT` defaults to 10 metered requests per session. `DEMO_HOURLY_LIMIT` defaults to 100 across the process. Voice, typed prompts, map requests, nearby spot actions and recipe requests count, including failed attempts. A request may use several provider calls. These counters are not a billing cap.
* Free hosting may take time to start after inactivity. Reload if a session expires. Before broader public release, add an edge rate limiter and durable shared state for multiple replicas.

## Local verification

From the repo root in a Python 3.12+ environment, run the following commands. Only the simulated menu and checkout work without dedicated provider keys.

```sh
python -m pip install -r backend/requirements.txt
python -m unittest backend.test_demo
python -m uvicorn backend.src.demo:app --host 127.0.0.1 --port 8080 --workers 1
```

Open [the local demo](http://127.0.0.1:8080/). Try a sample food checkout, a news request, a recipe, a route and a LinkedIn draft. Edit the draft and use **Publish to LinkedIn (demo)**. Confirm the message says nothing was posted. Check a second browser profile starts at Home with no draft.
