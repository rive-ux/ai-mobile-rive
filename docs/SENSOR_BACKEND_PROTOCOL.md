# Sensor, Slot, and Ramp Communication Protocol

This document defines the communication contract between field sensors, the
backend, and ramp controllers for a parking/access-control system.

## Core concepts

- **Slot**: A physical parking place or controlled position in the system.
- **Sensor**: Device that reports whether a slot is occupied, free, blocked, or
  offline.
- **Ramp**: Gate/barrier device that can be opened, denied, closed, or reset.
- **Backend**: Source of truth for slot state and ramp command decisions.

## Slot statuses

| Status | Meaning |
| --- | --- |
| `free` | Slot is available. |
| `occupied` | Slot is currently occupied. |
| `reserved` | Slot is reserved by the system. |
| `blocked` | Slot is not usable due to obstruction or operator action. |
| `offline` | Sensor or slot communication is unavailable. |

## Sensor event: change slot status

Sensors publish slot status changes to the backend.

`POST /api/sensor-events`

```json
{
  "event_id": "evt-20260429-0001",
  "sensor_id": "sensor-A1",
  "slot_id": "A-001",
  "status": "occupied",
  "confidence": 0.98,
  "observed_at": "2026-04-29T11:00:00Z",
  "metadata": {
    "battery_percent": 84,
    "signal_strength": -62
  }
}
```

### Required fields

- `event_id`: unique event identifier for idempotency.
- `sensor_id`: unique sensor identifier.
- `slot_id`: slot affected by the sensor reading.
- `status`: one of `free`, `occupied`, `reserved`, `blocked`, `offline`.
- `observed_at`: ISO-8601 UTC timestamp from the sensor or gateway.

### Backend behavior

1. Validate the payload.
2. Ignore duplicate `event_id` values.
3. Update the slot status in the system.
4. Store the latest sensor reading for traceability.
5. Return the updated slot state.

Example response:

```json
{
  "accepted": true,
  "slot": {
    "slot_id": "A-001",
    "status": "occupied",
    "updated_by": "sensor-A1",
    "updated_at": "2026-04-29T11:00:00Z"
  }
}
```

## Ramp commands

The backend sends commands to ramp controllers. A controller should acknowledge
the command and later send device telemetry if hardware execution succeeds or
fails.

`POST /api/ramp-commands`

```json
{
  "command_id": "cmd-20260429-0001",
  "ramp_id": "ramp-entry-1",
  "action": "open",
  "reason": "vehicle_authorized",
  "requested_by": "backend",
  "requested_at": "2026-04-29T11:00:05Z",
  "ttl_seconds": 15
}
```

### Supported actions

| Action | Meaning |
| --- | --- |
| `open` | Open the ramp for an authorized vehicle/person. |
| `deny` | Keep the ramp closed and mark the access attempt as denied. |
| `close` | Close the ramp after passage or timeout. |
| `reset` | Reset the ramp controller after a fault. |

Example response:

```json
{
  "accepted": true,
  "command": {
    "command_id": "cmd-20260429-0001",
    "ramp_id": "ramp-entry-1",
    "action": "open",
    "state": "open",
    "requested_at": "2026-04-29T11:00:05Z"
  }
}
```

## Simulation and integration rules

- In simulation mode, the backend updates in-memory slot and ramp state.
- In hardware integration mode, the same payloads can be forwarded through an
  MQTT topic, HTTP gateway, or device SDK adapter.
- Sensor events are the only automatic source of slot occupancy changes.
- Operator or reservation workflows may set `reserved` or `blocked`, but a live
  sensor reading still records the physical state and audit trail.
- Ramp actions do not change slot state directly; slot state changes only after
  a sensor event confirms vehicle presence or absence.

## Suggested MQTT topics

For deployments using MQTT instead of HTTP, use the same JSON payloads:

- Sensor events: `parking/sensors/{sensor_id}/events`
- Ramp commands: `parking/ramps/{ramp_id}/commands`
- Ramp telemetry: `parking/ramps/{ramp_id}/telemetry`

## Error format

```json
{
  "accepted": false,
  "error": {
    "code": "invalid_status",
    "message": "Unsupported slot status: busy"
  }
}
```
