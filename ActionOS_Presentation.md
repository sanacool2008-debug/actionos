# ActionOS — Presentation Content

Written slide by slide. Each `## Slide` heading is one slide: copy the bullets onto the slide, and use the **Say** lines as your speaker notes. Demo goes at the end (Slide 13 has a suggested flow you can follow or replace).

---

## Slide 1 — Title

# ActionOS
### A voice assistant that actually finishes the job — in English and Tamil

- Say "Alexa" — then just ask.
- Aparna (our assistant) listens, does the work, and shows the result on a touchscreen.
- Built with Sarvam AI · Zomato · LinkedIn · Google Maps
- *Your team names here*

**Say:** "Smart speakers are good at answering questions. We built one that completes real tasks — and speaks your language."

---

## Slide 2 — The Problem

- Today's voice assistants mostly **answer questions**: weather, timers, music.
- Ask them to actually **do something** — order food, write a post, find a recipe — and the answer is "Sorry, I can't do that."
- If they do act, they act **blindly** — no screen to review what they're about to do.
- And they barely speak **Indian languages**, leaving half the family out of the conversation.

**Say:** "We wanted an assistant that finishes the whole job, lets you check its work before anything goes public, and speaks Tamil as naturally as English."

---

## Slide 3 — What We Built

**ActionOS is a talking home display with three parts:**

| Part | What it is |
| --- | --- |
| 🎤 **The ear and voice** | A small mic + speaker unit (ReSpeaker). It listens for "Alexa" and speaks Aparna's replies. |
| 🖥️ **The face** | A touchscreen (1024×600). It shows every detail — dishes, news, drafts, routes. |
| 🧠 **The brain** | A computer program that understands the request, uses online services to complete it, and keeps the two devices in sync. |

- **Aparna** is the assistant's name and voice — powered by **Sarvam AI**.

**Say:** "Think of it as a helpful person with ears, a face, and a brain. You talk, Aparna listens and replies, and the screen shows the details she's talking about."

---

## Slide 4 — How It Works

1. **Wake it:** Say **"Alexa"** — the mic unit itself hears this, no cloud needed.
2. **Ask:** Speak naturally, in English or Tamil.
3. **It understands:** Sarvam AI turns speech into a plan — which task, what topic, which language.
4. **It acts:** Searches Zomato or the web, researches the topic, or drafts the post.
5. **It reports back:** Aparna speaks a short reply; the screen shows the full details.

> Speech in → real work done → answer spoken and shown.

**Say:** "Everything happens in one breath. The 'understands' step is the interesting part — Aparna decides *which* task you mean and *what* to search for, then every service gets only the piece it needs."

---

## Slide 5 — What It Can Do

| Try saying | What happens |
| --- | --- |
| "Find masala dosa on Zomato" | Nearby dishes, restaurants, prices and delivery times on screen. |
| "Tell me the latest news about robotics" | Aparna summarizes in 2–3 sentences; the screen shows the full briefing with sources. |
| "Create a LinkedIn post about voice AI in India" | It researches the topic, writes a draft, and waits for your approval. |
| "How do I make paneer butter masala?" | A recipe with ingredients and step-by-step cooking instructions. |
| "Take me to Marina Beach" | The route preview appears on the screen. |
| "Find the latest news on **that**" | It remembers your last conversation and builds on it. |

**Say:** "One device, six everyday jobs. Notice the last one — it remembers what you were talking about, like a person would."

---

## Slide 6 — It Speaks Your Language

- Commands and replies work in **English and Tamil**.
- Example: say "Alexa", then speak in Tamil — the screen switches and Aparna answers in Tamil.
- Same experience for everyone at home — no "English only" family member needed as translator.

**Say:** "Voice is the most natural interface in any language. Aparna understands both, so the whole household can use the same device."

---

## Slide 7 — Safety First: Voice Can Suggest, Never Finalize

- Voice **cannot** publish, approve, or pay. Ever. That rule is built in.
- Aparna can *draft* your LinkedIn post — but **only you** publish it, by tapping **Approve** on the screen.
- The exact draft is shown on screen before anything becomes public.
- Each draft can be approved **once** — no accidental double-posting.

**Say:** "This is our most important design rule. A voice in the kitchen can be heard by anyone — family, guests, even the TV. So the voice can prepare anything, but your finger on the screen is the only thing that makes it final."

---

## Slide 8 — It Remembers Your Conversation

- Wake it again mid-topic: "Turn that into a LinkedIn post", "Make it shorter" — it knows what "that" is.
- Ask **"What did we discuss last time?"** — it recalls your previous session.
- Say **"Forget our last conversation"** or **"Clear your memory"** — it deletes on your word.
- History is stored **on your own computer**, keeps the last three conversations, and auto-resets after 15 idle minutes.

**Say:** "Not a chatbot with amnesia. It carries the thread across turns, and you stay in control of what it keeps."

---

## Slide 9 — How It's Built (for the tech judges)

- **Hardware:** ESP32-S3 mic/speaker unit with **on-device wake-word detection**; ESP32-P4 touchscreen rendering the panel over USB.
- **Software:** Python backend (FastAPI, single worker) bridging both devices over USB serial.
- **Speech & understanding:** **Sarvam AI** — speech-to-text, intent planning, writing, and Aparna's voice (TTS) in English and Tamil.
- **Services:** Zomato & Swiggy (food search), Tavily (news search), Firecrawl (topic research), LinkedIn (publishing), Google Maps (routes).
- **Quality:** Unit-tested backend with mocked external calls; multi-step workflows orchestrated with LangGraph.

**Say:** "Wake detection runs on the board itself — no cloud round-trip just to notice you said 'Alexa'. The brain currently runs on a PC, and the same backend is designed to move onto a pocket-sized Linux board."

---

## Slide 10 — Runs Even Without the Hardware

- A **browser panel and voice lab** give the full experience with just a laptop and its mic.
- Every screen, every flow, every approval — identical to the device version.
- That means the demo works anywhere, on any Wi-Fi.

**Say:** "The boards make it a product; the browser makes it portable. Same backend, same behavior — the demo you're about to see runs on both."

---

## Slide 11 — What's Next

- **Shrink the brain:** Move the backend onto an **Arduino UNO Q** — the whole assistant on a pocket-sized board, no PC needed.
- **Offline music:** "Alexa, play music" — five local songs, touchscreen controls, works with no internet.
- **More services** behind the same voice-first, review-before-acting pattern.

**Say:** "The architecture was designed to shrink. Next stop: everything on one small board in the kitchen."

---

## Slide 12 — Why This Matters

- Voice assistants shouldn't stop at answering — they should **finish the job**.
- A screen makes voice **trustworthy** — see it, then approve it.
- Local languages make it **everyone's** assistant, not just English speakers.
- One pattern — *understand, act, show, ask before finalizing* — extends to any service.

# ActionOS: Talk to it. It listens, does the work, and shows you the proof.

**Say:** "Thank you — here's the live demo."

---

## Slide 13 — Demo *(add your recording/live demo here)*

Suggested 3-minute flow:

1. **News:** Say "Alexa" → "Tell me the latest news about space missions."
   Aparna summarizes aloud; the screen shows the briefing.
2. **Memory:** "Turn that into a LinkedIn post."
   The researched draft appears on screen — proof it remembered the topic.
3. **Approval:** Walk through **Approve & publish** (or tap **Discard** live — mention Approve posts for real).
4. **Kitchen:** "How do I make masala dosa?" — recipe with ingredients and steps on the touchscreen.
5. **Tamil:** One spoken Tamil command to show the language switch.

*Tip: keep the browser panel visible on the projector so the audience sees every screen change as Aparna speaks.*
