# Project commands

Use these from the project root.

## Run the app locally

The checked-in configuration defaults to mock mode, so startup will not open a serial port or command motors.

```bash
python -m rover --config config/rover.yaml
```

## Run with auto-reload during development

```bash
uvicorn rover.server:app --reload --host 127.0.0.1 --port 8001
```

This reloads the backend when Python files change. If you edit the frontend HTML/JS, refresh the browser tab to see the new page.

## Run all tests

```bash
python -m pytest -q
```

## Run a specific test file

```bash
python -m pytest -q tests/test_config.py
python -m pytest -q tests/test_drive.py
python -m pytest -q tests/test_supervisor.py
python -m pytest -q tests/test_weeder.py
python -m pytest -q tests/test_motor_link.py
```

## Install dependencies

```bash
python -m pip install -r requirements.txt
```

## Optional: create a virtual environment

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Run automated tests

```bash
python -B -m pytest -q -p no:cacheprovider
```

Automated tests use mock or fake serial devices and pytest is restricted to `tests/`. Manual hardware utilities are named `manual_serial_check.py` and `manual_motor_command.py`; the former requires `--hardware` and both are outside automated test discovery.

## Deliberately enable serial mode

Only use hardware mode after verifying the board, firmware, wiring, and safe test setup. Set `mock: false` and specify the verified serial port:

```yaml
serial:
  port: COM3   # replace with the verified port for the host
  baud: 115200
  mock: false
```

The app requires matching ACKs; a serial write alone is not reported as success. The firmware rejects rotary/lift activation because no physical weeder outputs are configured. Read [docs/communication_protocol.md](docs/communication_protocol.md) before connecting hardware.

For the API/dashboard URL, use the configured server host and port; defaults are `127.0.0.1:8001`.
