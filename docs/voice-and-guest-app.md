# HotelBot: Vapi, local LLM and guest application

This is an implemented prototype interface, not a deployed Vapi account or a validated autonomous physical delivery system. The backend uses ROS 2 Humble, the existing hotel room registry, and a separate acknowledged delivery intake service. The guest application is a responsive browser-based kiosk for selecting a room, item and quantity, asking TinyLlama to interpret free text, reviewing the resulting order, and requesting staff confirmation.

## Architecture

```mermaid
flowchart LR
  G[Guest browser / form] --> P[Order preview validator]
  T[Typed transcript] --> L[Local Ollama TinyLlama]
  V[Guest voice call] --> STT[Vapi configured speech-to-text]
  STT --> C[Vapi conversational LLM]
  C -->|prepare_delivery| P
  C -->|interpret_delivery| L
  L --> P
  P --> R[Active room and item registry]
  R --> Q[Readback + 5-minute preview token]
  Q -->|Explicit guest confirmation| S[ROS 2 delivery submit service]
  C -->|Configured text-to-speech| V
  S --> A[Await staff confirmation and loading]
  A --> N[Simulation task manager + Nav2]
  N --> M[AprilTag room verification]
  M --> F[Pickup and return]
```

- **Vapi** is the hosted voice conversation layer. Its chosen ASR, conversational LLM and TTS providers are configured in the user's Vapi assistant. It calls the backend's authenticated functions. No specific provider/model/voice is assumed to be deployed.
- **TinyLlama** is an optional local text interpreter via Ollama. It receives short transcripts, returns structured JSON and is checked against the active same-floor registry. It cannot access motor control, coordinates, terminal commands or navigation goals. On a Raspberry Pi, speed and memory need measurement; use a supported more capable local model if required. No speech-to-text is provided by TinyLlama itself.
- **Guest app** is a local web kiosk, independent of the Vapi cloud service for manual ordering. It uses the same preview/intake rules. A separate voice page can load Vapi's official widget when configured, so the normal order page does not load external code. The UI shows acknowledged request status, not fabricated live navigation progress.
- **Delivery intake** uses the custom `hotel_robot_interfaces/srv/SubmitDelivery` service at `/delivery/submit`. Only an accepted service response may say the order was received. Accepted orders enter `AWAITING_CONFIRMATION`; staff must issue confirmation and loading events before simulated motion.
- **Physical hardware mode** is proposal-only. It cannot submit orders to the experimental physical navigation stack. Motion remains a separately commissioned function.

## Quick demo without ROS or Vapi credentials

From the repository root, with Python 3:

```bash
python3 scripts/run_guest_preview.py
```

Open the printed local URL (by default `http://127.0.0.1:8081`) and enter the temporary access token printed in the terminal. The demo has two explicitly synthetic rooms and no physical robot, ROS, model or cloud dependency for manual order review. It never submits a real order. Free-text interpretation is optional and requires Ollama. Stop with Ctrl+C.

## Setup with ROS 2 simulation

1. Install ROS 2 Humble and the core dependencies in the [README](../README.md); rebuild the workspace so the new service is generated.
2. Use a measured/surveyed **simulation** registry and matching simulated/printed door tags, not the inactive template or demo registry. Follow [integration.md](integration.md).
3. For local LLM requests, install [Ollama](https://ollama.com/) on the trusted computer running the bridge. Start its local service and pull the model:
   ```bash
   ollama pull tinyllama
   ```
   Ollama's loopback API is `http://127.0.0.1:11434/api/generate`. The model is configurable with `ollama_model`. It uses [structured JSON output](https://docs.ollama.com/capabilities/structured-outputs), but schema validation cannot guarantee semantic accuracy, which is why the exact output is read back and confirmed. Test missing data, ambiguous rooms, corrections and model failures; do not claim model accuracy without measurement.
4. Generate separate random secrets in your private terminal. Keep them out of Git, logs and screenshots. Create the corresponding Vapi credential using the first value; distribute the kiosk access token privately to trusted demo users only.
   ```bash
   export VAPI_WEBHOOK_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
   export HOTEL_APP_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
   # Optional: set restricted Vapi PUBLIC key and existing assistant ID in this environment.
   # export VAPI_PUBLIC_KEY=...     # NEVER use a private API key
   # export VAPI_ASSISTANT_ID=...
   source /opt/ros/humble/setup.bash
   colcon build --symlink-install
   source install/setup.bash
   ros2 launch hotel_robot_navigation gazebo_simulation.launch.py \
     enable_demo_tasks:=true enable_voice:=true enable_guest_app:=true \
     registry_file:=/absolute/your_simulation_registry.json
   ```
   The guest app runs at loopback port 8081, webhook at 8080. If the app is opened on another machine, forward the app port through SSH or provide a reviewed, authenticated HTTPS deployment. Do not expose the ROS network, the kiosk or Ollama's port directly to the internet. `enable_guest_app` requires `enable_voice`.
5. Enter the kiosk token in the browser. Choose a room, item and quantity; review then confirm. With a live delivery manager, check `ros2 topic echo /delivery/status` and look for `AWAITING_CONFIRMATION`. In a separate staff terminal, publish `confirm` and `loaded` as documented in the integration guide. The web app only previews / submits an intake order; the actual ROS status is monitored by the staff terminal.
6. For a physical Pi bringup, add `enable_voice:=true enable_guest_app:=true` to the sensor-only launch from [hardware.md](hardware.md). The UI and Vapi operate in preview-only mode; the experimental delivery manager is never started on the real robot.

## Configure Vapi (optional, cloud and billing apply)

No Vapi assistant, phone number, account credential or public endpoint is provisioned by this repository. Configure the integration in your own account:

1. Create a voice assistant and select available STT, conversation model and TTS for your language. Use [assistant_prompt.txt](../vapi_llm_interface/config/assistant_prompt.txt) as the system instructions. Provide a greeting such as “Welcome to HotelBot. Which room and what would you like?”
2. Establish an HTTPS reverse proxy or authorized tunnel forwarding **only** POST `/vapi_webhook` to `127.0.0.1:8080`. Apply connection/time/rate limits. Never forward the kiosk, ROS DDS, SSH or Ollama APIs as part of that public endpoint.
3. Use Vapi's [server authentication](https://docs.vapi.ai/server-url/server-authentication) to create a credential with a bearer token in the `X-Vapi-Secret` header (no Bearer prefix). Set it to the same secret in your private environment.
4. In the dashboard, create the three [function tools](https://docs.vapi.ai/tools/custom-tools) from [vapi_tools.example.json](../vapi_llm_interface/config/vapi_tools.example.json). Substitute your HTTPS webhook URL and credential ID; attach all tools to the assistant. Set the tool/server timeout above local inference timeout where supported. For the fastest cloud path use `prepare_delivery` with fully collected structured arguments; use `interpret_delivery` for requests requiring local TinyLlama. Do not submit before the guest confirms the exact readback.
5. Optionally add Vapi to the browser app: configure an assistant-specific, origin-restricted **public** key with transient assistants disabled, and the saved assistant ID in the environment. The separate `/voice` page uses Vapi's [official web widget](https://docs.vapi.ai/chat/web-widget) when the guest requests voice. The widget requires internet, microphone consent and eligible secure context; the guest should see the provider's privacy/recording notice. No private Vapi credential or webhook secret is in frontend code.
6. Test first using non-sensitive fictional orders and the Vapi dashboard Test panel. Confirm the tool response says preview or awaiting staff, never “delivered.” If local model latency exceeds the tool timeout, use structured preview instead. Vapi and provider billing and recording settings belong to the account owner.

## Tool request/response and state machine

The webhook understands Vapi `message.type = "tool-calls"`, `message.call.id`, and `message.toolCallList` with function names/arguments and IDs. It responds with `results`, one matching toolCallId per call, and a flat JSON-encoded result string or flat error string.

| Tool | Parameters | Effect |
|---|---|---|
| prepare_delivery | room, item, quantity | Registry validation, preview only |
| interpret_delivery | transcript (up to 500 characters) | Local schema-guided LLM, validated preview only |
| submit_delivery | preview_token, confirmed=true | Same-call token, expires in five minutes, one-use; simulation-only intake |

New previews invalidate earlier previews for the same call. Tool retries use a bounded in-memory cache with payload fingerprints; intake has a second bounded in-memory de-duplication cache. These are not a durable booking database or production-grade identity/authorization service. Model-generated confirmation alone is not trustworthy permission to move the robot: staff confirmation remains mandatory. On uncertain acknowledgements, do not create another order; check with staff.

Loopback HTTP servers require separate shared access tokens; webhook uses constant-time secret comparison, size limits, no CORS and no prompt/caller payload logging. Browser app API is separate and does not receive the webhook secret. Use TLS, scoped end-user authentication and room authorization, durable idempotency, rate limiting and privacy/retention review before any multi-guest production deployment.

## Validation boundary

Unit tests and local HTTP tests cover authentication, request validation, preview expiry/call binding, replay and duplicate tool calls, local model response contract, intake and staff gating. Optional `python3 tests/browser_guest_smoke.py` tests the actual local UI with synthetic state, using Playwright and Chromium. Run core tests with `python3 -m unittest discover -s tests -v`. Actual Vapi calls, cloud endpoint, TinyLlama inference, ROS build/service, Gazebo navigation and hardware deployment require setup and runtime validation. The browser frontend and backend test fixtures do not prove robot delivery.
