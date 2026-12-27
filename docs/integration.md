# Experimental integration (simulation only)

The report proposes a local speech-to-text → TinyLlama → structured request → user confirmation → staff loading → Nav2 → independent room check → pickup → return workflow. The repository adds testable Python components and an opt-in ROS 2 simulator wrapper. This is new development code, not evidence that all stages have run.

1. Copy `hotel_robot_navigation/config/room_registry.example.json` to a new local config. Assign surveyed **simulation** poses (x, y, yaw), unique tag IDs, physically measured or simulated tag sizes, the current floor and service desk pose. Activate only known rooms. The template intentionally contains no invented registered rooms.
2. Add corresponding printed or simulated door markers and supply matching calibrated camera info. The report-inspired lounge and legacy corridor do not yet include actual visible tag textures. Do not fake successful detection.
3. Start Gazebo with `enable_demo_tasks:=true registry_file:=/absolute/path/to/your_registry.json`. Do not enable this node on a physical robot.
4. If Ollama and the TinyLlama model are already installed locally, `ros2 run hotel_robot_delivery interpret_request /absolute/path/to/your_registry.json "Bring two towels to Room 101"` generates a validated structured proposal; manually confirm before sending it. An offline model or JSON failure requires clarification. Vapi provides optional hosted speech-to-text and TTS once configured; offline local STT is not installed.
5. After the interpreter or staff provide a valid structured request, publish it explicitly (example only; configured room required):
   ```bash
   ros2 topic pub --once /delivery/request std_msgs/msg/String '{data: "{\"intent\":\"deliver\",\"room\":\"Room 101\",\"item\":\"towel\",\"quantity\":2}"}'
   ros2 topic pub --once /delivery/operator_event std_msgs/msg/String '{data: confirm}'
   ros2 topic pub --once /delivery/operator_event std_msgs/msg/String '{data: loaded}'
   ros2 topic echo /delivery/status
   ```
   After actual verified arrival, use `picked_up` to confirm simulated pickup. Only staff/operator events may progress confirmation and loading. The node emits status only, not a guest message or a lock command.
6. Try wrong tag, missing camera calibration, multiple tags, stale observations and excessive distance. These must not advance pickup. The default experimental verification thresholds are three consecutive frames within 0.8 m, fresh within one second; these are adjustable test values, not established accuracy or safe operating limits.
7. Verify timeout and retry/return behaviour in simulation before any extension. Real navigation cancellation, recovery/re-localization search, robust durable task logging, physical lock/guest notification, offline STT, per-floor map management, elevator integration, obstacle and safety validation remain future work. The implementation rejects cross-floor requests.

For inspection without ROS, `python3 -m unittest discover -s tests -v` exercises registry, task transition and room verification logic. The former Vapi direct-goal bridge has been replaced by the authenticated voice/guest intake bridge. See [voice and guest app](voice-and-guest-app.md) for the integrated app, LLM and optional Vapi launch. No voice request can bypass staff confirmation or command motion directly.
