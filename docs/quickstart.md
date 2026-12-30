# Simulation setup and technical validation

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

### Simulation motion command guard

The default simulation launch keeps its existing velocity route unchanged. Enable the experimental filter explicitly:

```bash
ros2 launch hotel_robot_navigation gazebo_simulation.launch.py enable_sim_guard:=true
```

In this mode, Nav2 or
teleop publishes `/cmd_vel`; the guard alone supplies the Gazebo plugin's
`/cmd_vel_guarded` topic. Use `/cmd_vel` when teleoperating and do not send
commands directly to the guarded output. The filter bounds linear/angular
speed, stops on stale or invalid scans/commands and scales speed around
nearby LiDAR returns. The thresholds (0.12 m stop and 0.32 m slowdown
clearance from the illustrative base) are provisional, not measured
physical braking distances. The guard is simulation-only. It cannot see
objects below the scan plane, catch unauthorized publishers to the output
topic, or guarantee safety if the ROS process or simulator itself fails.
The launch requests shutdown if the guard exits.

When the guard is enabled, inspect the output with `ros2 topic echo /cmd_vel_guarded` in a simulation
terminal; the live acceptance test is to compare the requested and guarded
velocity before/after placing an obstacle in the scan plane and interrupting
the LiDAR input. No real motor output is wired to this guard.

### Verification (simulation only)

Use separate sourced terminals:

```bash
ros2 topic echo /scan --once --qos-reliability best_effort
ros2 topic echo /odometry/filtered --once
ros2 topic echo /map --once --qos-durability transient_local
ros2 run tf2_ros tf2_echo map base_footprint
ros2 lifecycle get /planner_server
ros2 action info /navigate_to_pose
# If enable_sim_guard:=true:
ros2 topic info /cmd_vel_guarded -v
```

Only after checking the map and pose, try a nearby clear waypoint in RViz using Nav2 Goal. Do not infer successful navigation from a costmap screenshot alone. Record the actual action result, time, path length and clearance. The default report-inspired lounge includes boundary walls, partition, sofas, armchairs and tables; the original simplified corridor world remains available via the world launch argument. Neither file is the exact photographed scene, so the original assets and calibration must be supplied to reproduce the report figures.


## Additional subsystems

- [Hardware integration, ESP32, YDLIDAR X2 and reference wiring](hardware.md)
- [Delivery workflow and AprilTag integration](integration.md)
- [Vapi, local TinyLlama and guest application](voice-and-guest-app.md)
- [Room registry template](../hotel_robot_navigation/config/room_registry.example.json)

## Development verification

```bash
python3 -m unittest discover -s tests -v
```

Static regression and pure Python workflow tests do not require ROS 2. Live Humble/Gazebo, physical testing, model inference and quantitative results remain separate validation steps.
