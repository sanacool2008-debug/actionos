# ActionOS display for Madurai

Run ActionOS Connect once to generate setup.js. Open index.html locally or use index.html#food. The interactive preview and LVGL renderer share ui.js layouts. The home artwork, including the six shortcuts and Connect shortcut, is pre-rendered. LVGL provides touch targets, dynamic text, menu rows and QR graphics. The display tracks the latest food outcome in RAM. Maps and the shopping list use static examples. Kitchen shows a sample only in the standalone HTML preview. Open the served /panel/ page for automatic screen changes. The standalone HTML preview has no voice connection. Connect opens phone setup. See ../ActionOS_Connect.md for the ReSpeaker protocol and connector plan. No real order or payment is enabled.

## Build for ESP32-P4

Use an ESP-IDF 5.3+ environment with ESP32-P4 support and the JD9165 1024 x 600 board. Set ACTIONOS_BSP to the absolute path of the installed esp32_p4_s070_wba component (the directory containing its CMakeLists.txt and idf_component.yml). Alternatively install that component in display/components. Only the board library is needed from the reference setup. The component manager resolves LVGL 9.5, esp_lvgl_port, GT911 and panel drivers through the manifests. No Edge-FSC application source is included.

From this directory run `idf.py set-target esp32p4` and `idf.py build`. The custom partition table targets 16 MB flash and reserves 8 MB for the app. The two .bin files in main are embedded RGB565 image resources. Never flash these individually.

## Regenerate

The generated files are included. For changes to the UI, install Pillow and Playwright, install Playwright Chromium or set CHROME to the Chrome executable, then run `python generate.py`. This reads the original menu and non-payable QR samples from ../ActionOS_Display.html, which ../Food_Order_Demo.html opens at #food. It exports the layout tables, background resources, preview images and menu.js. Inner-screen text uses Montserrat on device and Segoe UI in the browser.

Scene source: [Holiday World Madurai](https://holiday-world-madurai.sabari-nagar-9083.chatgpt.site/madurai.webp), supplied as the visual reference. Check artwork reuse rights before distribution.

## Voice research

Set SARVAM_API_KEY, TAVILY_API_KEY, FIRECRAWL_API_KEY, LINKEDIN_AUTHOR_URN and LINKEDIN_ACCESS_TOKEN in backend/.env and restart the single-worker backend. Use /voice with /panel/ open or speak to the paired ReSpeaker. Try "Give me the latest news about robotics" or "Create a LinkedIn post about robotics in agriculture". News uses Tavily for the past day. LinkedIn uses Firecrawl web search. Sarvam generates the response. Browser source links are separate from the post.

Only Approve & publish sends the displayed draft publicly. Discard removes it. The P4 omits unsupported characters including emojis. The browser shows the complete draft. Rebuild and flash the display and restart panel_bridge.py for hardware review. After an uncertain response check LinkedIn before starting another draft.


## Kitchen

Open Kitchen on the served panel and enter a dish with servings, or ask Aparna
how to make it. Steps appear first. Select Ingredients for the checklist and Back to steps to resume.
Checks are local to the open recipe. Sarvam generates recipes, so verify quantities
and dietary requirements before cooking. Screen text is English. Voice supports
English and Tamil.

The P4 uses page 1 for scrollable recipes. Until the updated firmware is installed,
start panel_bridge.py with --legacy-kitchen to display voice recipes in the existing
read-only Live news view. On older firmware use the browser buttons to switch the P4 view. The old Kitchen touch tile retains its static example.
After updating firmware restart the bridge without that option.
## Google Maps

Enable Maps Static API, Places API (New) and Routes API in one billing-enabled
Google Cloud project. Restrict a server key to those APIs. In backend/.env set
GOOGLE_MAPS_API_KEY, MAP_START_LAT and MAP_START_LNG (decimal degrees).
Reuse SARVAM_API_KEY for voice. Install backend/requirements.txt and restart
the backend and panel bridge. Build and flash the updated display firmware
for USB map support.

Open /panel/ and choose Maps. Tap Go with an empty field to verify the origin.
Then enter a destination or use Mic in a WebM-capable browser on localhost
or HTTPS. Check the name and tap Go. The existing voice assistant also accepts
"Navigate to Madurai Junction" and the P4 can confirm with Go.
The server sends the query and fixed origin to Google and displays the first
match as a static driving route. There is no GPS tracking.
