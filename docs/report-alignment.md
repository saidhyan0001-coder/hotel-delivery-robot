# Phase 2 report traceability and evidence

This is an original technical summary of the supplied Phase 2 report, without publishing the report PDF, student IDs, signature pages or private submission metadata.

| Report reference | Repository change | Evidence / validation boundary |
| --- | --- | --- |
| 4.3–4.6, 5.2–5.5, 7.1 | Four wheel joints, explicit simulator dimensions, top LiDAR, forward camera and two simulated ultrasonic sensors; hardware notes | Drawing and assembled prototype documented; actual hardware measurements, power diagram, driver pins, payload and runtime pending |
| 4.7–4.8 | Updated architecture, ROS topics and TF ownership | Implementations differ in exact names from conceptual table; no verified physical integration |
| 4.9–4.17, 7.3 | Report-inspired lounge and existing simplified corridor world; Cartographer as default, mutually exclusive alternative SLAM Toolbox or saved-map AMCL; EKF, Nav2, layered costmaps | Prior report shows world, mapping, costmaps. Current Nav2 planner/controller choices are development baselines, not experimental outcomes. Full simulation test pending |
| 4.18–4.19, 7.2 | Front camera 36h11 node, shared inactive registry schema, calibrated distance and consecutive-frame rule | Prior marker decoding visual only. Real camera calibration and door tag placement, distance/lighting/angle and wrong-door tests pending |
| 4.20–4.22, 7.4 | Optional TinyLlama local text interpreter; explicit confirmations and simulation-only task manager | No selected speech engine, no validated model deployment/latency, no physical pickup or guest notification |
| 4.23, 7.5 | Registry floor check refuses cross-floor delivery | Elevator integration, secure compartment, docking, fleet coordination proposed only |

## Planned acceptance tests (no measured values yet)

| Test | Evidence to capture |
| --- | --- |
| Teleoperated mapping | Saved floor map, start/end coverage, drift and map accuracy |
| Localization | Ground-truth comparison and localization error statistics |
| Navigation | Repeated goal success/failure, elapsed time, path length, obstacle clearance and recovery |
| AprilTag | Per-frame decoded IDs, measured distance/orientation/light, incorrect or missing tag rejection |
| Local language inference | Valid/invalid transcripts, schema validation accuracy and inference latency on target hardware |
| Delivery workflow | Request, confirmation, loading, goal, verification, pickup, return/timeout; no unsafe completion |
| Physical prototype | Supervised motor/sensor commissioning, measured payload and runtime, safe stop checks |

The independent report specifies no experimentally established thresholds. The prototype code's example values are provisional and must be validated, not cited as report results.

## Subsequent hardware clarification

The team subsequently confirmed Raspberry Pi SBC, ESP32 MCU connected to ultrasound and MPU, USB camera, YDLIDAR, four Johnson motors and motor drivers. See [hardware stack](hardware.md) for the new integration profile and limits. This is additional team-provided hardware context, not measured Phase 2 performance.

## Subsequent LLM and guest application clarification

The optional Vapi voice tools, local TinyLlama structured interpreter, and browser guest kiosk now share validated intake and staff gates. See [voice and app integration](voice-and-guest-app.md); no live cloud, model, ROS or physical benchmarks are claimed.
