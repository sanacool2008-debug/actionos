# ActionOS • Resolution 05

The opening film lasts 2 minutes 5 seconds at 1920 × 1080, 30 fps. It introduces the Sarvam Year-End Hackathon project in the first person. The narrative is an illustrative morning. The home screen is from ActionOS. The route, prices, hardware diagram, editor and news clippings are illustrations.

## Add your hardware demo

Place your footage immediately after the final card, at 00:02:05:00. The music fades out and the narrator leaves space for the device audio. For a natural cut, start the footage with the home screen and an audible request. The finished opening already has captions. The SRT is an optional separate track for an editor.

For a direct join, put the supplied ActionOS.mp4 next to append_demo.py and run `python append_demo.py "your-recording.mp4"`. Requires FFmpeg and FFprobe on PATH. The script makes a new ActionOS-with-demo.mp4, fits the recording inside the frame without cropping, and keeps the demo audio if present.

## Edit the film

Use Node.js 22 or 24 on Windows, with Impact, Georgia, Consolas, Arial and Nirmala UI installed. Run `npm ci` and `npm run studio`. Edit src.jsx to change the scenes. The composition is called Resolution05. Run `npm run render` for the subtitled version. For a clean copy use `npx remotion render src.jsx Resolution05 clean.mp4 --props=props-clean.json`. The first render may download a Chromium browser. The alternative command `node build.cjs` uses CHROME_BIN if you set it to a local Chromium headless-shell executable.

The supplied narration, score and mix are already rendered. No account keys are required for visual edits. Speech uses Sarvam Bulbul v4 Flash with Aparna. The original instrumental was generated with Sound. In public/, v0.wav to v15.wav correspond to the 16 paragraphs of script.txt. The project uses public/mix.m4a for playback.

To replace a sentence, edit script.txt, move the matching WAV out of public/, set SARVAM_API_KEY in the local environment and run `python narrate.py` with httpx and python-dotenv installed. This uses your Sarvam account. Run `python prepare.py` to regenerate the mix, estimated caption timings, and scene starts from the recordings. Check timings after edits. The mix is fixed at 125 seconds.

## Cue sheet

| Time | Visual |
| --- | --- |
| 00:00 | Blank post, news detours and clock |
| 00:23 | Stop Procrastinating and the ActionOS reveal |
| 00:32 | Voice request and news briefing |
| 00:46 | Context and a LinkedIn draft for review |
| 01:03 | Lemon rice for four, a budget and directions |
| 01:25 | Sarvam speech recognition, task selection and Arduino UNO Q |
| 01:43 | English, Tamil and Tanglish |
| 01:51 | Return to the draft |
| 01:58 | Handoff to live demonstration |
| 02:05 | Start your recording |
