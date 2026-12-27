# Design and Development of a ROS-Based Hotel Delivery Robot

Phase 2 engineering project (2026–27), Robotics & Automation, JSS Academy of Technical Education, Bengaluru. The goal is to transport small hotel amenities between a service desk and guest rooms, using ROS 2, a mobile base, LiDAR mapping, indoor navigation and independent AprilTag destination verification.

## Our physical robot

<p align="center">
  <img src="docs/images/physical-robot-front.jpg" alt="Actual assembled four-wheel HotelBot prototype with a top-mounted LiDAR, USB webcam and LCD" width="310" />
</p>

<p align="center"><em>The team's real assembled hotel delivery robot, photographed during Phase 2.</em></p>

The physical prototype uses a Raspberry Pi SBC, an ESP32 sensor microcontroller, four Johnson DC motors with motor-driver boards, YDLIDAR, a USB webcam, and two ultrasonic sensors. The following are original project photos and screenshots extracted from the team report, not generated illustrations.

## Project gallery

### Mechanical design and hardware

| CAD model | Assembled prototype |
| :---: | :---: |
| ![Original CAD drawing showing the front, side, rear and isometric views](docs/images/cad-drawing.jpg) | ![Open electronics bay and closed front of the actual assembled robot](docs/images/physical-robot-open-and-closed.jpg) |
| Phase 2 CAD drawing; the 138 × 178 × 192 mm envelope is the CAD model, not a measured physical build. | Four-wheel MDF prototype, open and closed views. |

| Electronics bay | Sensor and status hardware |
| :---: | :---: |
| ![Open robot electronics bay, visible computing and power components, and wiring](docs/images/electronics-bay.jpg) | ![Rotating LiDAR, LCD status display and front ultrasonic modules](docs/images/lidar-lcd-ultrasonic.jpg) |
| Actual internal layout and wiring as photographed; exact pinout remains a proposed reference in the hardware guide. | Top-mounted LiDAR, LCD and lower front ultrasonic sensors. |

### ROS 2 simulation, mapping and perception

![Gazebo hotel-like simulation with RViz partial occupancy map and keyboard control](docs/images/gazebo-rviz-mapping.jpg)

*Phase 2 Gazebo and RViz screenshot: the occupancy map was produced during teleoperated exploration.*

![RViz costmap and corresponding Gazebo lounge view](docs/images/gazebo-rviz-costmaps.jpg)

*Phase 2 costmap visualizations show obstacles and inflation regions; quantitative navigation testing is still pending.*

<p align="center"><img src="docs/images/apriltag-36h11-detection.jpg" alt="AprilTag 36h11 visualization displaying decoded IDs 0–23 and colored overlays" width="600" /></p>

*AprilTag 36h11 marker decoding visualization (IDs 0–23). It demonstrates tag detection, not validated delivery at a real door.*

![Two frames showing the real robot at different positions on an indoor floor](docs/images/prototype-motion-frames.jpg)

*Two frames from a prototype motion clip; the control mode is not established, so this is not a claim of autonomous navigation.*

[Image sources and evidence notes](docs/images/README.md).

## What the Phase 2 report establishes

| Objective | Demonstrated in Phase 2 evidence | Development code in this repository / remaining work |
| --- | --- | --- |
| Design | CAD envelope approximately 138 mm wide × 178 mm deep × 192 mm high; assembled two-tier MDF four-wheel mobile prototype | Four-wheel skid-steer Gazebo model; model geometry is illustrative, not a measured physical prototype |
| AprilTag | 36h11 tag decoding visualization (IDs 0–23) | Forward camera detector, calibrated range and consecutive-frame acceptance rule; door trials still pending |
| Simulation | Hotel-like Gazebo world, teleoperated map and costmap visualizations | Cartographer 2D + EKF + Nav2 configurations; saved-map AMCL mode; actual navigation goal and quantitative measurements still pending |
| Integration | Proposed architecture and mobile base movement | Local LLM, optional Vapi cloud voice, guest web application and simulation-only task manager; real voice, guest notification, secure handoff, elevator use, and complete physical delivery not validated |

The report describes several **proposed** subsystems, not completed tests. This repository contains development implementations of those designs. No autonomous physical navigation, real-door verification success rate, voice accuracy, latency, payload, or elevator results are claimed. See [report traceability](docs/report-alignment.md) and [hardware notes](docs/hardware.md).

## Architecture

```mermaid
flowchart LR
  L[2D LiDAR /scan] --> C[Cartographer]
  O[Wheel odometry /odom] --> E[EKF]
  I[IMU /imu/data_raw] --> E
  E -->|/odometry/filtered| C
  E -->|odom to base_footprint| T[TF tree]
  C -->|map to odom| T
  C -->|/map| N[Nav2]
  L --> N
  U[Two front ultrasonic sensors] --> N
  T --> N
  F[Front camera and calibration] --> A[AprilTag 36h11]
  A -->|/tag_detections| D[Delivery task manager - experimental]
  R[Room registry] --> A
  R --> D
  G[Guest app / Vapi voice] --> V[Structured preview / optional TinyLlama]
  V -->|Confirmed, validated intake| D
  D -->|NavigateToPose| N
  N -->|/cmd_vel| B[Four-wheel simulated base]
```

Use exactly one `map → odom` source. EKF publishes `odom → base_footprint`; robot state publisher supplies the body and sensor transforms. Cartographer is the report-aligned mapping backend, SLAM Toolbox is an alternative, and AMCL is the saved-map localization mode.

## Build and run the simulation

Ubuntu 22.04, ROS 2 Humble, Gazebo Classic. Install ROS 2 according to the [official Humble instructions](https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debs.html), then:

```bash
sudo apt install -y ros-humble-nav2-bringup ros-humble-robot-localization \
  ros-humble-cartographer-ros ros-humble-slam-toolbox \
  ros-humble-gazebo-ros-pkgs ros-humble-xacro ros-humble-robot-state-publisher \
  ros-humble-joint-state-publisher ros-humble-cv-bridge python3-opencv \
  python3-numpy python3-colcon-common-extensions python3-rosdep
git clone https://github.com/saidhyan0001-coder/hotel-delivery-robot.git
cd hotel-delivery-robot
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
ros2 launch hotel_robot_navigation gazebo_simulation.launch.py
```

The wrapper `bash run_ros2_humble.sh` also supports simulation. The following are alternatives, not simultaneous mapping nodes:

```bash
# Headless simulation:
ros2 launch hotel_robot_navigation gazebo_simulation.launch.py gui:=false
# Alternative backend:
ros2 launch hotel_robot_navigation gazebo_simulation.launch.py mapping_mode:=slam_toolbox
# After teleoperated mapping, save an occupancy grid:
ros2 run nav2_map_server map_saver_cli -f ~/hotel_floor_1
# Stop the mapping session before launching localization on a saved map.
ros2 launch hotel_robot_navigation gazebo_simulation.launch.py mapping_mode:=localization map:=$HOME/hotel_floor_1.yaml
```

Initialize AMCL's pose in RViz before sending goals when using a saved map.

### Verification (simulation only)

Use separate sourced terminals:

```bash
ros2 topic echo /scan --once --qos-reliability best_effort
ros2 topic echo /odometry/filtered --once
ros2 topic echo /map --once --qos-durability transient_local
ros2 run tf2_ros tf2_echo map base_footprint
ros2 lifecycle get /planner_server
ros2 action info /navigate_to_pose
```

Only after checking the map and pose, try a nearby clear waypoint in RViz using Nav2 Goal. Do not infer successful navigation from a costmap screenshot alone. Record the actual action result, time, path length and clearance. The default report-inspired lounge includes boundary walls, partition, sofas, armchairs and tables; the original simplified corridor world remains available via the world launch argument. Neither file is the exact photographed scene, so the original assets and calibration must be supplied to reproduce the report figures.

## AprilTag and integration

The detector uses the forward-facing camera and the 36h11 dictionary. It publishes per-frame detections to `/tag_detections`; range is unknown without matching camera intrinsics and a measured tag size. An inactive [room registry template](hotel_robot_navigation/config/room_registry.example.json) is provided. Do not activate a room before surveying its pose and assigning a real tag.

The experimental task manager is disabled by default. It validates intent/room/item/quantity, waits for explicit request confirmation and loading, sends Nav2 goals and verifies the expected tag over consecutive nearby frames before entering pickup. Missing/mismatched/ambiguous or uncalibrated tags cannot authorize handoff. A bounded retry escalates to staff and triggers a return attempt. No real lock, speaker, messaging, elevator or other release actuator is controlled. See [integration setup and tests](docs/integration.md).

The integrated **HotelBot guest application** provides manual ordering and optional local TinyLlama text interpretation plus Vapi speech-to-text, conversational LLM and text-to-speech (configured externally). Voice and app submit only validated requests through the ROS 2 intake service; staff must confirm and load before the simulator moves. The new Vapi endpoint replaces the previous direct Nav2 dispatch. Real cloud credentials, speech performance and physical motion remain unverified. Standalone 2D visualizers are legacy demos, not secure public webhooks. The separate Lumina app remains unrelated.

To preview the frontend without ROS or Vapi credentials:

```bash
python3 scripts/run_guest_preview.py
```

Open the local URL and enter the temporary token. The demo uses synthetic rooms and is strictly preview-only. See [complete voice, LLM and guest-app setup](docs/voice-and-guest-app.md) for Vapi function configuration, build and launch options, and how to connect the simulation task manager.

## Physical prototype

The confirmed hardware stack is Raspberry Pi SBC + ESP32 sensor microcontroller, YDLIDAR (X2 profile), top-mounted USB camera, two ultrasonic modules, MPU sensor, and four Johnson geared DC motors with motor-driver boards. No wheel encoders were confirmed. This repository now includes the official YDLIDAR Humble installation script/config, ESP32 sensor firmware reference and ROS 2 serial bridge, USB camera launch, scan-derived localization/odometry development profile, and a separately gated four-motor reference driver. Sensor-only bringup is the default; physical navigation planning and motor commissioning are separate opt-ins. See the complete [hardware stack, wiring boundaries, topic flow and deployment guide](docs/hardware.md). Actual pins, driver type and dimensions must be checked on the prototype; live hardware validation remains pending.

## Development verification

```bash
python3 -m unittest discover -s tests -v
```

The static regression and pure workflow tests do not require ROS 2. Live ROS 2 Humble/Gazebo, physical testing, model-inference benchmarking and quantitative results remain separate, required verification steps.
