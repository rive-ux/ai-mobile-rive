from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class SlotStatus(str, Enum):
    FREE = "free"
    OCCUPIED = "occupied"
    RESERVED = "reserved"
    BLOCKED = "blocked"
    OFFLINE = "offline"


class RampAction(str, Enum):
    OPEN = "open"
    DENY = "deny"
    CLOSE = "close"
    RESET = "reset"


class RampStatus(str, Enum):
    OPEN = "open"
    CLOSED = "closed"
    DENIED = "denied"


@dataclass
class ParkingSlot:
    slot_id: str
    status: SlotStatus = SlotStatus.FREE
    sensor_id: str | None = None
    last_event_id: str | None = None
    updated_at: str = field(default_factory=lambda: _utc_now())


@dataclass
class Ramp:
    ramp_id: str
    status: RampStatus = RampStatus.CLOSED
    last_command_id: str | None = None
    updated_at: str = field(default_factory=lambda: _utc_now())


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _require(payload: dict[str, Any], field_name: str) -> Any:
    if field_name not in payload:
        raise ValueError(f"Missing required field: {field_name}")
    return payload[field_name]


class ParkingBackend:
    """In-memory backend for sensor events, slot state, and ramp commands."""

    def __init__(self) -> None:
        self.slots: dict[str, ParkingSlot] = {}
        self.ramps: dict[str, Ramp] = {}
        self.sensor_slots: dict[str, str] = {}
        self.sensor_events: dict[str, dict[str, Any]] = {}
        self.sensor_event_slots: dict[str, str] = {}
        self.ramp_commands: dict[str, dict[str, Any]] = {}

    def register_slot(self, slot_id: str, sensor_id: str | None = None) -> ParkingSlot:
        slot = ParkingSlot(slot_id=slot_id, sensor_id=sensor_id)
        self.slots[slot_id] = slot
        if sensor_id:
            self.sensor_slots[sensor_id] = slot_id
        return slot

    def register_ramp(self, ramp_id: str) -> Ramp:
        ramp = Ramp(ramp_id=ramp_id)
        self.ramps[ramp_id] = ramp
        return ramp

    def ingest_sensor_event(self, payload: dict[str, Any]) -> dict[str, Any]:
        event_id = _require(payload, "event_id")
        if event_id in self.sensor_events:
            slot_id = self.sensor_event_slots[event_id]
            return self._slot_response(self.slots[slot_id], accepted=False, duplicate=True)

        sensor_id = _require(payload, "sensor_id")
        slot_id = payload.get("slot_id") or self.sensor_slots.get(sensor_id)
        if not slot_id:
            raise ValueError(f"Sensor is not linked to a slot: {sensor_id}")

        status = SlotStatus(_require(payload, "status"))
        observed_at = _require(payload, "observed_at")
        slot = self.slots.get(slot_id)
        if not slot:
            slot = self.register_slot(slot_id, sensor_id=sensor_id)
        slot.sensor_id = sensor_id
        self.sensor_slots[sensor_id] = slot_id

        slot.status = status
        slot.last_event_id = event_id
        slot.updated_at = observed_at
        self.sensor_events[event_id] = payload
        self.sensor_event_slots[event_id] = slot_id
        return self._slot_response(slot)

    def get_slot(self, slot_id: str) -> ParkingSlot:
        return self.slots[slot_id]

    def get_ramp(self, ramp_id: str) -> Ramp:
        return self.ramps[ramp_id]

    def _slot_response(
        self, slot: ParkingSlot, accepted: bool = True, duplicate: bool = False
    ) -> dict[str, Any]:
        return {
            "accepted": accepted,
            "duplicate": duplicate,
            "slot": {
                "slot_id": slot.slot_id,
                "status": slot.status.value,
                "updated_by": slot.sensor_id,
                "updated_at": slot.updated_at,
                "last_event_id": slot.last_event_id,
            },
        }

    def send_ramp_command(self, payload: dict[str, Any]) -> dict[str, Any]:
        command_id = _require(payload, "command_id")
        if command_id in self.ramp_commands:
            ramp_id = _require(payload, "ramp_id")
            return self._ramp_response(self.ramps[ramp_id], RampAction(_require(payload, "action")), duplicate=True)

        ramp_id = _require(payload, "ramp_id")
        action = RampAction(_require(payload, "action"))
        _require(payload, "requested_at")
        ramp = self.ramps.get(ramp_id) or self.register_ramp(ramp_id)

        if action == RampAction.OPEN:
            ramp.status = RampStatus.OPEN
        elif action == RampAction.DENY:
            ramp.status = RampStatus.DENIED
        elif action == RampAction.CLOSE:
            ramp.status = RampStatus.CLOSED
        elif action == RampAction.RESET:
            ramp.status = RampStatus.CLOSED

        ramp.last_command_id = command_id
        ramp.updated_at = _utc_now()
        self.ramp_commands[command_id] = payload
        return self._ramp_response(ramp, action)

    def _ramp_response(
        self, ramp: Ramp, action: RampAction, accepted: bool = True, duplicate: bool = False
    ) -> dict[str, Any]:
        return {
            "accepted": accepted,
            "duplicate": duplicate,
            "command": {
                "command_id": ramp.last_command_id,
                "ramp_id": ramp.ramp_id,
                "action": action.value,
                "state": ramp.status.value,
                "updated_at": ramp.updated_at,
            },
        }
