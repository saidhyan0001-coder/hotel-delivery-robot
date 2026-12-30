<div align="center">

# HotelBot | ROS 2 Delivery Robot

**Autonomous indoor service robotics · Embedded sensing · AI-assisted interaction**

`ROS 2 Humble` · `Python / C++` · `Nav2` · `Cartographer` · `Gazebo / RViz` · `ESP32`

<img src="docs/images/physical-robot-front.jpg" alt="Actual four-wheel HotelBot prototype with YDLIDAR, USB webcam and LCD" width="290" />

*Final-year Robotics & Automation project · JSS Academy of Technical Education, Bengaluru*

[Live guest app](https://project-major-tau.vercel.app/) · [Frontend source](https://github.com/saidhyan0001-coder/project-major) · [Architecture](architecture.md) · [Setup](docs/quickstart.md) · [Hardware](docs/hardware.md) · [Voice & App](docs/voice-and-guest-app.md) · [Full gallery](docs/images/README.md)

</div>

## System overview

HotelBot is a four-wheel skid-steer indoor delivery platform designed for hotel amenity transport. The ROS 2 stack integrates LiDAR-based SLAM, navigation, fiducial perception and a structured guest-order workflow.

| Subsystem | Implementation |
| :--- | :--- |
| **Compute & control** | Raspberry Pi SBC; ESP32 USB-serial sensor bridge; four Johnson geared DC motors and motor-driver boards |
| **Perception** | YDLIDAR X2 `LaserScan`; USB camera; AprilTag 36h11 decoding; dual ultrasonic modules; MPU inertial sensing |
| **Localization** | Cartographer 2D scan matching; simulation EKF and TF2; experimental physical scan-derived odometry; saved-map AMCL alternative |
| **Navigation** | Nav2 behavior trees, global planning, DWB local control, layered costmaps and obstacle inflation |
| **AI & HRI** | Vapi speech interface, optional local TinyLlama via Ollama, JSON schema validation and responsive HotelBot guest kiosk |
| **Orchestration** | ROS 2 service intake, request confirmation, Nav2 action dispatch, independent room verification and fault escalation in simulation |

## Live guest ordering demo

[**Open The Willow — Hotel Room Service ↗**](https://project-major-tau.vercel.app/)

The companion [React/TypeScript + FastAPI application](https://github.com/saidhyan0001-coder/project-major) provides a server-priced menu, cart and explicit order confirmation, browser voice/text ordering, and private-token order tracking. Its public deployment uses a mock conversation provider and temporary storage; it is a UI/API demonstration, not a live robot dispatch endpoint. The ROS 2-connected local guest kiosk, TinyLlama and optional Vapi integration remain documented in [Voice & App](docs/voice-and-guest-app.md).

## Architecture

```mermaid
flowchart LR
  S["YDLIDAR + ESP32 sensors"] --> P["ROS 2 sensor topics"]
  P --> L["SLAM / localization"]
  L --> N["Nav2 planner + controller"]
  C["USB camera"] --> A["AprilTag verification"]
  G["Guest UI / Vapi"] --> I["TinyLlama / validated intent"]
  I --> T["Delivery state machine"]
  T -->|Staff confirms + loads| N
  N --> B["Simulated base"]
  A --> T
```

## Prototype & simulation

| Mechanical CAD | Actual robot |
| :---: | :---: |
| ![CAD orthographic and isometric views](docs/images/cad-drawing.jpg) | ![Physical prototype open and closed](docs/images/physical-robot-open-and-closed.jpg) |

| Gazebo + RViz mapping | AprilTag perception |
| :---: | :---: |
| ![Simulated occupancy map](docs/images/gazebo-rviz-mapping.jpg) | ![AprilTag decoding](docs/images/apriltag-36h11-detection.jpg) |

[View all nine original project figures, including electronics and sensor close-ups →](docs/images/README.md)

## Quick start

```bash
# After sourcing ROS 2 Humble and installing dependencies
colcon build --symlink-install
source install/setup.bash
ros2 launch hotel_robot_navigation gazebo_simulation.launch.py

# Standalone guest-interface preview (no ROS required)
python3 scripts/run_guest_preview.py

# Regression tests
python3 -m unittest discover -s tests -v
```

**Validation:** 36 code/configuration/HTTP tests passed, including opt-in simulation velocity filtering and navigation deadline logic. Phase 2 evidence includes an assembled prototype, teleoperated mapping, costmaps and marker decoding. Autonomous physical operation, live Vapi calls and quantitative performance remain unvalidated; the hardware launch is sensor-first and opt-in. See [technical setup](docs/quickstart.md), [report traceability](docs/report-alignment.md), and [Wren reference comparison](docs/wren-comparison.md).
