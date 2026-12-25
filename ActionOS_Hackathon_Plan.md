# ActionOS | Five-day hackathon plan

Keep the [product vision](ActionOS_High_Level_Plan.md) as the backlog. These daily targets can move. Keep a working version at the end of each day and drop optional work whenever it threatens the demo.

## One useful outcome

Someone preparing dinner can decide what to cook and save what they need without switching apps. Start with Smart Indian Kitchen because the result has value even without a commerce account.

> “I have rice and curd. Help me make curd rice for two.”

Show a short recipe with quantities. Let the user mark ingredients they already have, remove anything unwanted, then tap Save. Reopen the list after restarting. If nothing is missing, go straight to cooking steps. Saving a list never places an order.

## Four build days

| Day | Build in priority order | End the day by showing |
|---|---|---|
| 1 — Prove the path | Run a small Python API on UNO Q. Use one local recipe, typed input, a simple browser view and SQLite. Try a short ReSpeaker recording with Sarvam transcription and fetch one screen on the P4 early. | A request becomes an editable, saved shopping list. Record which hardware links worked. |
| 2 — Make it voice-first | Connect push-to-talk to Sarvam speech recognition. Show the transcript for correction. Use Sarvam to interpret dish, servings and pantry items against a small recipe set. Ask for missing details. | Speak a request, correct one item and save the right quantities. Keep typed input available. |
| 3 — Complete the device experience | Connect the P4 to the same backend session as voice. Add recipe, ingredient selection, review, save and reopen. Test on UNO Q without a development laptop. | Finish the whole flow on the device. Cancel saves nothing and repeated taps create only one list. |
| 4 — Stabilize and rehearse | Test cold boot, silence, network timeout, an unsupported dish and an empty list. Fix blockers first. Save a known working build and setup notes. | Run three consecutive demos from a clean start. Freeze the best version and prepare a short shot list. |
| 5 — Record and submit | Record a clean take first. Complete pending fixes only if they affect the demo or submission. Retest any change and retain the first recording. | Check video playback, setup instructions, submission links and disclosure of any simulated steps. |

## How to use the existing code

- **Backend** — Follow the LinkedIn project's `src/models.py`, `nodes.py`, `status_router.py` and `workflow.py` split. Route requests through interpretation, recipe selection and review. Resume on an explicit save or cancel event. Keep list calculations and persistence in Python.
- **Display** — Adapt EdgeFSC's `esp32-p4/main` Wi-Fi, API client and LVGL screen patterns. Start with polling the current session. Keep the browser view if the board stalls.
- **Voice** — Check the actual board on day one. EdgeFSC documents XIAO ESP32-S3 Wi-Fi audio in `voice/esp32-s3` and has a Python WAV client in `voice/ptt_client.py`. Choose one working path. Verify audio format before adding spoken replies.
- Keep both reference projects untouched. Use fresh configuration and synthetic demo data.

## Scope decisions

If UNO Q setup stalls, run the same API on a laptop and disclose that dependency. If speech fails, preserve the typed flow. If generation is unreliable, use curated recipes. Keep the strongest working combination.

After the core flow passes, choose at most one extension based on time. Try a second language, spoken cooking steps, or a local MCP grocery cart with explicit review and clearly labeled simulated checkout. Defer live payments, phone-based MCP registration and extra categories unless the plan changes.

## Recording outline

Open with the dinner question. Show the physical device hearing it, the recipe for two, and the user correcting the list. Reopen the saved result. Close by identifying what ran on the device, what Sarvam handled and any fallback used.
