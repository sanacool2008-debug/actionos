# ActionOS

Run from the project root with Python 3.11 or newer in PowerShell. Skip the first two lines when the environment is already installed.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend/requirements.txt
.\.venv\Scripts\python -m unittest backend.test_api -v
.\.venv\Scripts\python -m uvicorn backend.src.main:app --port 8092 --no-access-log
~~~

Open http://127.0.0.1:8092/docs for the API. In another terminal try the local MCP server with sample coordinates.

~~~powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8092/food/search -ContentType application/json -Body '{"provider":"demo","text":"dosa","latitude":12.9763,"longitude":77.5929}' | ConvertTo-Json -Depth 8
~~~

The demo starts an MCP process per search and uses a small vegetarian menu. Results preserve provider structured content or a list of text blocks. Text blocks may contain JSON. The root page serves the independent display prototype. Its sample menu and QR are not connected to the API yet.

## Live configuration

Copy backend/.env.example to backend/.env once. Set SARVAM_API_KEY for POST /tasks, SWIGGY_ACCESS_TOKEN for the swiggy provider and ZOMATO_ACCESS_TOKEN for the zomato provider. Restart the server. GET /health checks whether variables are set, not whether credentials work.

- POST /food/search accepts a dish name. Set provider to swiggy or zomato to send the query and coordinates to that MCP server. No automatic demo fallback.
- POST /tasks accepts the same fields with a transcript in text. It sends text to Sarvam even with the demo provider. LangGraph routes to clarification or menu search. Set vegetarian to true to enforce the provider's veg filter.
- Swiggy requires authorized access. See [onboarding](https://mcp.swiggy.com/builders/docs/operate/access/). The app accepts an existing bearer token. OAuth login and refresh are pending.

Keep the API on loopback. Only search_menu is called. There is no order placement or payment operation.

## Zomato connectivity

Set ZOMATO_ACCESS_TOKEN in backend/.env to a bearer token issued by Zomato. The zomato provider sends it as the Authorization header to https://mcp-server.zomato.com/mcp on each search. There is no OAuth login or callback. GET /health reports whether the variable is set, not whether the token is valid.

The Zomato MCP schema rejects coordinates. The provider reads the account's first saved address with get_saved_addresses_for_user and passes its address_id to get_restaurants_for_keyword with the extracted dish keyword. Set vegetarian to true to mention the preference in the personalization context. Results are restaurants, not individual dishes.

The VS Code MCP entry in .vscode/mcp.json reads the same token from the ZOMATO_ACCESS_TOKEN environment variable, since VS Code cannot load backend/.env.

## Voice lab

Open http://localhost:8092/voice and record a question. POST /voice sends the clip to Sarvam speech-to-text, routes the transcript through the workflow with the zomato provider, and returns Sarvam text-to-speech audio of the answer plus per-stage timings. The spoken answer names the top restaurant with its rating and delivery time. Pass ?provider=demo for the offline sample menu instead.
