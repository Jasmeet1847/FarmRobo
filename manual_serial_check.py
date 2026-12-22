#!/usr/bin/env python3
"""Explicit, manual serial hardware check. Never used by pytest."""
import argparse
import sys
sys.path.insert(0, '.')

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--hardware", action="store_true", help="confirm that the selected port is connected to hardware")
parser.add_argument("--port", required=True, help="verified ESP32 serial port")
parser.add_argument("--baud", type=int, default=115200)
args = parser.parse_args()
if not args.hardware:
    raise SystemExit("Refusing to access a serial device without --hardware.")

try:
    import serial
    print("[OK] pyserial imported")
    
    # Check available ports
    try:
        from serial.tools import list_ports
        ports = list(list_ports.comports())
        print(f"\n[OK] Available ports: {len(ports)}")
        for port in ports:
            print(f"  - {port.device}: {port.description}")
    except Exception as e:
        print(f"[ERROR] Error listing ports: {e}")
    
    # Opening this port and sending the command can move connected hardware.
    print(f"\nTrying to open {args.port}...")
    try:
        ser = serial.Serial(args.port, args.baud, timeout=0.2, write_timeout=1)
        print(f"[OK] {args.port} opened successfully")
        
        # Try to send a drive command
        print("\nTest 1: Send D,0.5,0.5 (drive both motors)")
        ser.write(b"D,0.5,0.5\n")
        ser.flush()
        print("  [OK] Command sent")
        
        import time
        deadline = time.monotonic() + 0.5
        responses = []
        while time.monotonic() < deadline:
            line = ser.readline()
            if line:
                text = line.decode("utf-8", errors="ignore").strip()
                if text:
                    print(f"  -> Response: {text}")
                    responses.append(text)
        
        if not responses:
            print("  [ERROR] No response received - ESP32 not responding!")
        else:
            print("  [OK] Response received")
        
        # Try to send telemetry request
        print("\nTest 2: Send T (telemetry request)")
        ser.write(b"T\n")
        ser.flush()
        
        deadline = time.monotonic() + 0.5
        while time.monotonic() < deadline:
            line = ser.readline()
            if line:
                text = line.decode("utf-8", errors="ignore").strip()
                if text:
                    print(f"  -> {text}")
        
        ser.close()
        print("\n[OK] Connection closed")
        
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        import traceback
        traceback.print_exc()
        
except ImportError as e:
    print(f"[ERROR] pyserial not installed: {e}")
