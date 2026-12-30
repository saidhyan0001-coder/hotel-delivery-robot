# Wren reference and HotelBot reliability improvements

Reviewed [Jaisal Jain's Wren delivery robot](https://github.com/JaisalJain/wren_delivery_robot/tree/87e81a954f8564fbf6f481436350743a42c731f8)
at commit `87e81a954f8564fbf6f481436350743a42c731f8` (the project identifies its
code and models as [Apache-2.0](https://github.com/JaisalJain/wren_delivery_robot/blob/87e81a954f8564fbf6f481436350743a42c731f8/LICENSE)).
Wren runs an eight-room hotel in ROS 2 Jazzy and Gazebo Harmonic with a separate
3D/Blender asset pipeline, simulated docking and FastAPI/Preact pages.
HotelBot is a distinct ROS 2 Humble/Gazebo Classic project with actual
Raspberry Pi, ESP32, YDLIDAR X2, four-motor prototype, separate Willow frontend,
Cartographer baseline and alternative SLAM/localization routes.

| Wren reference pattern | HotelBot adaptation or current boundary |
| --- | --- |
| A final check on every wheel command, with LiDAR loss stopping movement | An original opt-in simulation-only velocity guard for HotelBot's illustrative geometry, without changing the default Gazebo or physical motor commissioning paths. |
| Explicit deadlines and unique tokens on robot actions | Original single-flight Nav2 goal tracking with an optional deadline. A missing or unknown result goes to staff-required and requests cancellation where possible. Late callbacks do not authorize handoff or a replacement trip. |
| Staff loading, correct door tag, pickup timeout and return | Already present in HotelBot; retained. The uncommissioned room registry remains inactive. |
| Saved maps, sophisticated docking and additional point-cloud safety observations | Not transplanted: HotelBot has a different physics engine, sensors and mapping profile; docking and physical safety commissioning still need independent validation. |
| Durable order log, reboot recovery, room-specific keys, operational guest/staff suite | Useful next steps, not implemented or claimed here. Existing Willow/HotelBot interfaces are preserved. |
| Extensive live Gazebo measurement runs and cinematic assets | Wren-specific results and media. None are copied or claimed as HotelBot results. |

Wren's [navigation safety configuration](https://github.com/JaisalJain/wren_delivery_robot/blob/87e81a954f8564fbf6f481436350743a42c731f8/src/hotel_navigation/config/collision_monitor.yaml)
and [delivery action state machine](https://github.com/JaisalJain/wren_delivery_robot/blob/87e81a954f8564fbf6f481436350743a42c731f8/src/hotel_delivery/hotel_delivery/machine.py)
informed the design comparison. No Wren source files, textures, models, film,
web code, or benchmarks were imported. The new guard and action tracker are
original implementations for HotelBot's existing interfaces.

## Validation status

- Run `python3 -m unittest discover -s tests -v` to verify the pure guard policy,
  topic routing, workflow timeout, stale token handling and all previous tests.
- A reported navigation timeout means cancellation was requested if an action
  handle was available. It does **not** guarantee that Nav2 accepted or completed
  cancellation. The simulation needs operator intervention and a fresh state;
  it will not dispatch another delivery automatically.
- The experimental launch flags default off: use `enable_sim_guard:=true` to test the guard and `enable_demo_tasks:=true enable_navigation_deadline:=true` for the action deadline. The default navigation launch is unchanged.
- Full ROS 2 Humble/Gazebo Classic launch and goal execution remain to be tested on
  the target Ubuntu installation. Check /scan, the final velocity topic and
  Nav2 action results. No physical or live-simulation safety certification is
  implied. See [quickstart](quickstart.md).
