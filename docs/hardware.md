# Hardware and design scope

## CAD and physical prototype

The Phase 2 drawing gives a compact envelope of approximately **138 mm width × 178 mm depth × 192 mm height**. These are CAD dimensions, not measurements of the separate MDF prototype. The built body consists of two MDF tiers on a slotted metal chassis, with four treaded wheels and geared DC motors. The documented visible components are a rotating 2D LiDAR, forward-facing Logitech 720p USB webcam, 16×2 LCD, two lower-front ultrasonic modules, Raspberry Pi-class SBC, motor driver/regulator boards, separate power bank and battery pack. IMU and encoder integration are proposed, not verified by prototype photographs.

The simulator uses its own illustrative 0.35 × 0.35 × 0.80 m body, 0.05 m wheel radius, 0.30 m track, four wheel joints, top LiDAR and forward camera. These are existing development model assumptions, not calibrated hardware dimensions. The CAD drawing is not a production manufacturing file; the measured physical geometry and inertia are missing. Use the symbolic differential-drive model as an approximation for the four-wheel skid-steer base; determine effective track and skid losses experimentally.

## Commissioning gates

- Record model numbers, motor ratings, actual supply voltage and driver current rating and protective devices.
- Measure wheel radius, effective track, wheelbase, real footprint, sensor transforms, and encoder scaling.
- Verify GPIO assignments from the actual wiring; existing experimental drivers have conflicting pin defaults (motor, ultrasonic). Do not run them on hardware until a verified pin map and motor driver design are provided.
- Use the actual two front ultrasonic modules; existing hardware driver contains a legacy three-sensor implementation and is not the commissioned configuration.
- Configure the actual LiDAR driver and camera driver, camera calibration and range topics; ensure a safe supervised test area, independent emergency stop, watchdog and hardware power isolation.
- Validate base, sensors, odometry, map/localization and obstacle handling separately before attempting autonomous physical navigation. The hardware launch is gated, and the delivery manager is simulation-only.

The report's estimated component costs total ₹21,910; this is not a bill of materials with verified purchased parts, nor a claim of actual expenditure.
