# FieldRover

This repository is the first vertical slice for a mechanical inter-row weeding rover aimed at sugarcane. The v1 scope is intentionally narrow: one acre, inter-row weed removal, no machine learning, no camera, and no ROS 2.

## Hardware ideas translated to software ideas

This project is built for a collaborator who is not expected to know electronics. The simplest way to understand the hardware is to map it onto software patterns:

- A microcontroller unit (MCU) is like a real-time control loop: it reacts quickly to sensor inputs and drives the motors without waiting for a larger operating system.
- A central processing unit (CPU), such as a Raspberry Pi, is like the application layer: it runs the web dashboard, stores telemetry, and manages higher-level decisions.
- A pulse width modulation (PWM) signal is like a software throttle value: it tells the motor driver how hard to push, but it is encoded as a periodic switching pattern instead of a continuous analogue voltage.
- A watchdog is like a health monitor that resets an unsafe state if the heartbeat stops.
- A relay is like a digital switch in software: it turns a path on or off rather than smoothly varying the output.
- A limit switch is like a Boolean guard condition: it says whether the actuator reached the end of travel.
- A current sensor is like a load meter: it measures how hard the machine is working and helps detect jams.

## P0 execution

Run the prototype with:

```bash
python -m rover --config config/rover.yaml
```

The server serves the dashboard and accepts keyboard teleop over a WebSocket. The mock motor link simulates the actuator travel and the soil-load increase without hardware.

## Status of claims

The repository is intentionally scoped to the P0 prototype. That means the following are tested in simulation and therefore proven in software only:

- drive mixing and deadband logic
- weeder state transitions
- config validation
- mock serial command protocol
- the FastAPI dashboard and teleop interface

The following remain unverified in hardware and are explicitly simulated only:

- actual motor current levels
- real battery voltage and current behaviour
- the true actuator travel time and limit switch timing
- any physical load from soil or weeds

## Physical constants that still need real measurement

This list is deliberately explicit because the project requirements say to flag guesses:

- row spacing: 1.2 m is assumed and must be field measured
- crop safe margin: 0.25 m is assumed and must be field measured
- tool width: 0.7 m is derived from row spacing and safe margin and must be confirmed in the field
- working speed: 0.5 m/s is a design target, not a measured field result
- battery capacity requirement: 1,200 Wh is a design minimum, not a validated field number
- PWM current calibration constant: the value 117.6 millivolts per ampere is a datasheet value and must be verified with a clamp meter
- jam current threshold: 9,000 milliamperes is a design estimate and must be calibrated in real soil and trash
- actuator travel time: 3.0 s is a design estimate and must be measured on the actual hardware
- lift travel timer fallback: 3.0 s is an estimate that must be measured on the real actuator
- ground pressure tolerance and traction behaviour are unverified until the machine is tested in saturated soil

## Repository layout

```text
config/rover.yaml
firmware/esp32_motor_controller/esp32_motor_controller.ino
rover/
web/
tests/
docs/
requirements.txt
requirements-pi.txt
pyproject.toml
```
