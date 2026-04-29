# ai-mobile-rive

This repository now includes a minimal parking sensor/backend/ramp simulation.

## What is defined

- Sensor-to-backend payload for changing a slot status.
- Backend-to-ramp payload for `open`, `deny`, `close`, and `reset` commands.
- In-memory backend logic that applies sensor events to slot state.
- Unit tests for slot status changes and ramp command behavior.

See [`docs/SENSOR_BACKEND_PROTOCOL.md`](docs/SENSOR_BACKEND_PROTOCOL.md) for
the payload contract.

## Run tests

```bash
python3 -m unittest discover -s tests
```