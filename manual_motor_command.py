#!/usr/bin/env python3
"""Explicit mock-first motor-link command check. Never used by pytest."""
import argparse
import sys
sys.path.insert(0, '.')

from rover.config import load_config
from rover.motor_link import MotorLink
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--hardware", action="store_true", help="send the test drive command to the configured hardware port")
args = parser.parse_args()

config_path = Path("config/rover.yaml")
if not config_path.exists():
    print("[ERROR] config/rover.yaml not found")
    sys.exit(1)

cfg = load_config(config_path)

print("[OK] Creating MotorLink with config:")
print(f"     Port: {cfg.serial.port}")
print(f"     Baud: {cfg.serial.baud}")
print(f"     Mock: {not args.hardware}")
print("")

motor = MotorLink(
    mock=not args.hardware,
    port=cfg.serial.port,
    baud=cfg.serial.baud,
    ack_timeout_s=cfg.serial.ack_timeout_s,
    reconnect_interval_s=cfg.serial.reconnect_interval_s,
)

print("[OK] Sending test drive command: D,0.5,0.5")
result = motor.send_drive(0.5, 0.5)

print(f"     Result: {result}")
print(f"     ACK: {motor.last_drive_ack}")
print(f"     Error: {motor.last_drive_error}")
print("")

if result and motor.last_drive_ack:
    print("[SUCCESS] Command acknowledged!")
    print("The UI should now show: 'Command Acknowledged'")
else:
    print("[FAILED] Command failed")
    print(f"Error: {motor.last_drive_error}")
