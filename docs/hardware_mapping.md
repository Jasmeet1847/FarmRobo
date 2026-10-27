# Hardware concepts mapped to software concepts

This note is intended for a collaborator without an electronics background. The goal is to treat the robot hardware as a collection of software-like building blocks.

## Power and energy

A battery is the same idea as a rechargeable energy reservoir. If a software program is a process that consumes CPU time, then a robot motor is a process that consumes electrical power. The battery must have enough energy to complete the work window without losing the tool or the drive system.

## Current and voltage

Voltage is the push behind charge, and current is the flow. In software terms, voltage is like a pipeline pressure value and current is like the amount of work being requested through the pipeline. A motor that is loaded by mud or a jam will draw more current, just as a CPU task that is doing more work will use more processing time.

## Pulse width modulation

Pulse width modulation, or PWM, is a way to command a motor using an on-and-off signal instead of a continuous analogue value. In software terms, this is the same as sending a duty cycle, where the signal is active for a portion of each time slice. The average value controls how strongly the motor responds.

## Microcontroller unit and central processing unit

A microcontroller unit, or MCU, is like a small, deterministic control loop. It should be used for hard real-time tasks such as motor drivers, watchdogs, and limit-switch checks. A central processing unit, or CPU, such as the Raspberry Pi, is more like the application environment: it handles the web interface, logging, and higher-level orchestration.

## Relay and switch

A relay is like a software gate. It is either open or closed. The system uses one relay to energise the actuator in the up direction and another to energise it in the down direction. Both must never be active at the same time, because that would short the driver path in the same way that a software module must not set two mutually exclusive outputs at once.

## Limit switch

A limit switch is like a binary sensor: it says either yes or no. In software terms, it is a guard condition. If the actuator reaches an end stop, the controller can stop sending the command and preserve the hardware.

## Current sensor

A current sensor is like a telemetry signal showing the load on a software subsystem. A rising current means the machine is working harder. If the current rises sharply and stays high, the controller should treat it like a jam instead of continuing blindly into the obstruction.

## Watchdog

A watchdog is like a heartbeat checker in software. If the message stream stops, the system assumes the controller has lost contact and transitions to a safe state. In this design, silence from the command stream is the stop signal.

## Safe state

The safe state is a design principle, not an afterthought. In software terms, it is the default fallback state. For this rover, the safe state means the tracks are stopped and the tool is raised.
