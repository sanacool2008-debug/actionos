# ActionOS — Your Everyday AI Companion

> Just say it. Get it done.

**High-level concept | Draft v0.1 | Sarvam AI Year-End Hackathon | Stop Procrastinating track**

## 1. Vision

ActionOS is a standalone, voice-first physical AI companion for everyday life in India. Instead of opening multiple applications, users describe what they want, review the proposed action on a touchscreen, and approve it. The device connects to external services through MCP and uses Sarvam AI for conversational intelligence.

The goal is to reduce the friction between intention and action: ordering dinner, paying a bill, planning a meal, booking entertainment, discovering news or managing daily work.

## 2. Core principles

- Voice-first, touchscreen-assisted interaction.
- Standalone operation without a connected laptop or desktop after setup.
- Indian household and consumer use cases first; multilingual support where practical.
- Real-world actions through authorized MCP integrations.
- Explicit confirmation before purchases, payments, bookings or publishing.
- Extensible capabilities through a phone-based MCP management portal.
- Safe development mode without real financial transactions.
- Modular architecture: categories, providers and UI components can change independently.

## 3. Hardware concept

| Component | Role |
|---|---|
| Arduino UNO Q | Linux backend, AI orchestration, MCP client, local web portal and persistence |
| ESP32-P4 7-inch touchscreen | LVGL interface, action review, confirmations, QR display and status |
| ReSpeaker Lite | Voice capture and audio interface, subject to hardware/audio testing |
| Mobile phone | Initial configuration, provider authentication, UPI authorization and optional video viewing |
| Network | Local device communication and internet access to AI and MCP services |

## 4. High-level architecture

```mermaid
flowchart TD
    U[User] --> V[ReSpeaker Lite]
    U --> D[ESP32-P4 / LVGL]
    V <--> B[Arduino UNO Q backend]
    D <--> B
    P[Mobile browser] <--> B
    B <--> S[Sarvam AI: STT / LLM / TTS]
    B <--> M[Universal MCP client]
    M <--> C[Commerce and payments MCPs]
    M <--> R[Recipe, news and research MCPs]
    M <--> W[Productivity MCPs]
    B <--> L[Local configuration and state]
```

UNO Q is the central runtime. ESP32 renders structured UI data rather than executing AI-generated firmware. External AI and service calls require internet access.

## 5. Proposed categories — payment-enabled workflows first

| Priority order | Category | Candidate MCPs | Intended experience | QR capability |
|---|---|---|---|---|
| 1 | Payments & Bills | Shop by Razorpay; Setu API via custom MCP as alternative | Fetch and pay household bills, recharge, explore LPG refill booking | Merchant payment QR, subject to checkout testing |
| 2 | Food Ordering | Swiggy Food; Zomato | Discover food, review cart, order and track | Merchant payment QR |
| 3 | Grocery Shopping | Swiggy Instamart; Zepto as candidate | Purchase groceries and household essentials | Instamart payment QR; Zepto unverified |
| 4 | Movies & Entertainment | District; Swiggy Scenes | Movie seats, shows and event tickets | Provider-dependent; District format needs testing |
| 5 | Restaurant Booking | Swiggy Dineout; District | Discover restaurants and reserve tables | Eligible paid reservations |
| 6 | Smart Indian Kitchen | Tavily; TheMealDB; Swiggy Instamart | Recipes, guided cooking, video links and ingredient purchases | Video link QR; merchant QR for groceries |
| 7 | Top News | Tavily | Current national, international and regional news | Not required |
| 8 | AI Radar | Tavily; GitHub MCP | AI releases, research and trending projects | Not required |
| 9 | Content Creator | LinkedIn via Composio; Tavily | Research, draft, review and publish posts | Not required |
| 10 | Personal Productivity | Gmail and Google Calendar via Composio | Email, schedules, reminders and daily planning | Not required |

This is a candidate list, not a commitment to implement every integration. Provider access, current tool schemas and regional availability must be checked before implementation.

## 6. Payments & Bills

Proposed UI groups: LPG cylinder, electricity, water, piped gas, broadband, mobile postpaid, supported prepaid recharge, DTH, FASTag, municipal taxes, credit card bills, insurance and other supported billers.

Shop by Razorpay is the candidate consumer MCP. Its previously reviewed documentation lists Bharat Connect bill categories, including LPG. Actual LPG refill initiation (rather than payment of an existing bill), individual biller coverage and authenticated checkout remain unverified. Do not assume every mobile operator or biller is available.

Flow: discover biller → identify consumer → fetch bill or supported booking options → review final amount → confirm → merchant checkout → display QR/link → verify payment → receipt.

Razorpay merchant Developer MCP is a separate service for merchant payment testing and management; it is not a substitute for consumer bill payment or LPG booking.

## 7. Smart Indian Kitchen

- Ask for a regional Indian recipe, including vegetarian or non-vegetarian preferences and serving size.
- Retrieve relevant recipes using Tavily and/or TheMealDB; use Sarvam LLM to organize ingredients and steps.
- Display recipe cards, ingredient quantities, step-by-step guidance and cooking timers.
- Provide voice navigation and read instructions aloud.
- Show a source-linked cooking video if available; generate a local QR from the video URL for viewing on a phone.
- Optionally identify missing ingredients and prepare an Instamart cart for review and payment.
- Keep recipe sources visible and avoid inventing video links. Regional recipe coverage needs testing.

## 8. Unified user experience

Home screen: ten category shortcuts, voice input, connectivity indicator, pending actions and access to ActionOS Connect. The precise visual layout is intentionally undecided.

Common screens: discovery results, details, selection, review, confirmation, payment, success/failure and history. Specialized views can include seat maps, recipe steps, news cards and post previews.

The agent produces validated declarative UI data; LVGL renders supported reusable components. Specialized provider interfaces may need adapters. No runtime execution of generated C/C++ code is required.

## 9. Transaction and QR workflow

1. User requests an action by voice or touch.
2. Sarvam interprets intent; UNO Q selects authorized MCP tools.
3. MCP returns options, prices and relevant details.
4. ESP32 displays a review screen with the final amount and terms.
5. User explicitly confirms the specific transaction.
6. Merchant MCP initiates checkout and returns supported payment information.
7. ESP32 displays the merchant QR image or renders the supplied payment URI.
8. User authorizes payment on a phone.
9. UNO Q checks the provider's payment and order status before showing success.

Three distinct QR types:

| QR type | Source | Purpose |
|---|---|---|
| Configuration QR | ActionOS | Open local MCP management portal |
| Payment QR | Merchant MCP payment data | Authorize an approved payment |
| Content QR | ActionOS from verified URL | Open recipe videos, articles or other content |

Never generate an independent payment destination for a merchant transaction. Handle expiry, cancellation, price changes, duplicate requests and uncertain payment outcomes. Never request UPI PINs.

## 10. ActionOS Connect — extensible MCP platform

A Connect option on LVGL displays a short-lived pairing QR containing the UNO Q management portal address. The phone opens the portal on the same network.

Portal capabilities:

- Add a remote MCP endpoint or choose a preconfigured provider.
- Configure supported transport and authentication.
- Authenticate, test connection and discover tools.
- Review and approve tool permissions before enabling.
- Enable, disable, remove and monitor integrations.
- Select development, sandbox or production environment.
- Manage credentials securely and view redacted execution logs.

New approved tools can be registered with the agent without reflashing ESP32. Generic UI support is reusable; complex workflows may still need adapters. Provider OAuth registration and redirect requirements may prevent some services from authenticating directly through a private IP. Use secure credential submission, pairing and approved callback arrangements.

## 11. Backend concept

| Module | Responsibility |
|---|---|
| Voice pipeline | Sarvam STT and TTS; microphone and speaker integration |
| Agent runtime | Sarvam LLM, intent routing and tool orchestration |
| MCP registry/client | Connection lifecycle, tool discovery, permissions and execution |
| Workflow adapters | Normalize commerce, recipes, news and productivity responses |
| Approval engine | Bind approvals to specific actions and transaction details |
| Payment manager | Merchant checkout, QR handling and status reconciliation |
| UI engine | Validated JSON screens and reusable component contracts |
| Management portal | Mobile configuration and pairing |
| Local state | Preferences, timers, transaction state and secure credential references |
| Device gateway | REST/WebSocket communication with ESP32 |

Candidate stack: Python, FastAPI, Python MCP SDK, optional LangGraph, SQLite, HTML/HTMX, ESP-IDF and LVGL. These are proposed choices, not fixed implementation requirements.

## 12. Development and sandbox strategy

| Mode | Behavior |
|---|---|
| Development | Local mock MCPs, synthetic data, non-payable demo QR and simulated status changes |
| Sandbox | Official provider test environments where access is confirmed |
| Production | Authorized real services with explicit transaction approval |

Use real read-only news and recipe services where practical. Keep commerce demos simulated until sandbox or production access is deliberately enabled. Razorpay merchant Test Mode can test supported merchant payment flows but does not establish a consumer MCP sandbox. Setu Bharat Connect test APIs are a candidate subject to onboarding. No public Shop by Razorpay consumer sandbox has been confirmed.

Separate credentials and endpoints by environment. Enforce environment restrictions on the backend, not just the UI. Clearly label simulated transactions and never silently fall back to live checkout.

## 13. Security and reliability

- Secure credentials on UNO Q; avoid exposing them to ESP32 or logs.
- Pair and authenticate devices and portal users; use secure transport for credentials.
- Restrict MCP destinations and local packages; treat tool output as untrusted data.
- Require explicit approval for consequential actions and reapproval if material details change.
- Use idempotency and provider status reconciliation to prevent duplicate purchases.
- Minimize personal data and support disconnecting integrations.
- Provide clear offline, unavailable, failed and pending states.

## 14. Phased delivery

| Phase | Goal |
|---|---|
| 1 — Foundation | UNO Q backend, ESP32 connectivity, voice loop, generic UI and mock MCP |
| 2 — Extensibility | Connect QR, mobile portal, dynamic tool discovery and permissions |
| 3 — Commerce | Food or grocery review, confirmation, demo QR and payment status |
| 4 — Smart Kitchen | Indian recipes, video QR, guided steps and optional ingredient cart |
| 5 — Expansion | Bills, movies, news, AI Radar, creator and productivity as access permits |
| 6 — Showcase | Reliable standalone demo, recovery flows, documentation and presentation |

## 15. Proposed hackathon demonstration

1. Scan Connect QR and register a permitted MCP from a phone.
2. Show its discovered capability on ESP32 without reflashing firmware.
3. Ask for an Indian recipe and display guided cooking steps and a related video QR.
4. Prepare a missing-ingredient cart, review it and approve a simulated checkout.
5. Display a clearly labeled non-payable demo QR and simulate verified completion.
6. Show a bill payment or movie booking flow if provider access is available.

The flagship innovation is the combination of physical voice-first interaction, dynamic MCP onboarding, reusable UI, cross-service workflows and safe transaction approvals.

## 16. Open decisions and validation gates

- Final category list, navigation style and visual design.
- Sarvam model selection, language coverage and latency.
- UNO Q / ESP32 / ReSpeaker connectivity, memory, audio and performance.
- Provider authentication, commercial permissions, regional availability and tool schemas.
- Consumer MCP sandbox access, LPG refill booking and actual checkout QR formats.
- Whether generic UI is sufficient or dedicated seat-map and commerce adapters are needed.
- Scope of the final hackathon demo and any additional hardware.

No live transactions, hardware tests or authenticated MCP tests were performed for this planning document.

## 17. Candidate integration references

- Sarvam AI: https://docs.sarvam.ai/
- Swiggy MCP developer portal: https://mcp.swiggy.com/builders/developers/
- Zomato MCP: https://github.com/Zomato/mcp-server-manifest
- District MCP: https://studio.district.in/mcp/
- Shop by Razorpay: https://merchants.agent.razorpay.com/
- Razorpay merchant MCP: https://github.com/razorpay/razorpay-mcp-server
- Tavily MCP: https://github.com/tavily-ai/tavily-mcp
- TheMealDB: https://www.themealdb.com/
- Composio: https://composio.dev/toolkits
- GitHub MCP: https://github.com/github/github-mcp-server
- MCP specification: https://modelcontextprotocol.io/

These are planning references from the earlier discussion, not a fresh verification of each provider's current capabilities.

---

**Working positioning:** ActionOS is an extensible physical AI companion that turns everyday intentions into guided, approved actions — with Sarvam AI, MCP and a standalone touchscreen experience.
