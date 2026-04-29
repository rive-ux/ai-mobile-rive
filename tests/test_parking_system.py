import unittest

from src.parking_system import ParkingBackend, RampAction, RampStatus, SlotStatus


class ParkingBackendTest(unittest.TestCase):
    def test_sensor_event_changes_slot_to_occupied(self):
        backend = ParkingBackend()
        result = backend.ingest_sensor_event(
            {
                "event_id": "evt-001",
                "sensor_id": "sensor-a1",
                "slot_id": "A-001",
                "status": "occupied",
                "confidence": 0.97,
                "observed_at": "2026-04-29T11:00:00Z",
            }
        )

        self.assertTrue(result["accepted"])
        self.assertEqual(result["slot"]["status"], SlotStatus.OCCUPIED.value)
        self.assertEqual(backend.get_slot("A-001").status, SlotStatus.OCCUPIED)
        self.assertEqual(backend.get_slot("A-001").sensor_id, "sensor-a1")

    def test_sensor_event_changes_slot_to_free(self):
        backend = ParkingBackend()
        backend.ingest_sensor_event(
            {
                "event_id": "evt-002",
                "sensor_id": "sensor-a1",
                "slot_id": "A-001",
                "status": "occupied",
                "confidence": 0.93,
                "observed_at": "2026-04-29T11:00:00Z",
            }
        )
        result = backend.ingest_sensor_event(
            {
                "event_id": "evt-003",
                "sensor_id": "sensor-a1",
                "slot_id": "A-001",
                "status": "free",
                "confidence": 0.95,
                "observed_at": "2026-04-29T11:05:00Z",
            }
        )

        self.assertEqual(result["slot"]["status"], SlotStatus.FREE.value)
        self.assertEqual(backend.get_slot("A-001").status, SlotStatus.FREE)

    def test_duplicate_sensor_event_is_idempotent(self):
        backend = ParkingBackend()
        result = backend.ingest_sensor_event(
            {
                "event_id": "evt-004",
                "sensor_id": "sensor-a2",
                "slot_id": "A-002",
                "status": "occupied",
                "confidence": 0.91,
                "observed_at": "2026-04-29T11:00:00Z",
            }
        )
        duplicate = backend.ingest_sensor_event(
            {
                "event_id": "evt-004",
                "sensor_id": "sensor-a2",
                "slot_id": "A-002",
                "status": "free",
                "confidence": 0.91,
                "observed_at": "2026-04-29T11:01:00Z",
            }
        )

        self.assertFalse(duplicate["accepted"])
        self.assertEqual(duplicate["slot"]["status"], result["slot"]["status"])
        self.assertEqual(backend.get_slot("A-002").status, SlotStatus.OCCUPIED)

    def test_duplicate_sensor_event_without_slot_id_is_idempotent(self):
        backend = ParkingBackend()
        backend.register_slot("A-003", sensor_id="sensor-a3")
        result = backend.ingest_sensor_event(
            {
                "event_id": "evt-006",
                "sensor_id": "sensor-a3",
                "status": "occupied",
                "confidence": 0.91,
                "observed_at": "2026-04-29T11:00:00Z",
            }
        )
        duplicate = backend.ingest_sensor_event(
            {
                "event_id": "evt-006",
                "sensor_id": "sensor-a3",
                "status": "free",
                "confidence": 0.91,
                "observed_at": "2026-04-29T11:01:00Z",
            }
        )

        self.assertFalse(duplicate["accepted"])
        self.assertEqual(duplicate["slot"]["status"], result["slot"]["status"])
        self.assertEqual(backend.get_slot("A-003").status, SlotStatus.OCCUPIED)

    def test_open_ramp_command(self):
        backend = ParkingBackend()
        result = backend.send_ramp_command(
            {
                "command_id": "cmd-001",
                "ramp_id": "R-IN-01",
                "action": "open",
                "reason": "valid_ticket",
                "requested_by": "backend",
                "requested_at": "2026-04-29T11:00:00Z",
            }
        )

        self.assertTrue(result["accepted"])
        self.assertEqual(result["command"]["action"], RampAction.OPEN.value)
        self.assertEqual(result["command"]["state"], RampStatus.OPEN.value)
        self.assertEqual(backend.get_ramp("R-IN-01").status, RampStatus.OPEN)

    def test_deny_ramp_command_keeps_ramp_closed(self):
        backend = ParkingBackend()
        result = backend.send_ramp_command(
            {
                "command_id": "cmd-002",
                "ramp_id": "R-IN-01",
                "action": "deny",
                "reason": "parking_full",
                "requested_by": "backend",
                "requested_at": "2026-04-29T11:01:00Z",
            }
        )

        self.assertEqual(result["command"]["action"], RampAction.DENY.value)
        self.assertEqual(result["command"]["state"], RampStatus.DENIED.value)
        self.assertEqual(backend.get_ramp("R-IN-01").status, RampStatus.DENIED)

    def test_reset_ramp_command_returns_ramp_to_closed(self):
        backend = ParkingBackend()
        backend.send_ramp_command(
            {
                "command_id": "cmd-003",
                "ramp_id": "R-IN-01",
                "action": "open",
                "reason": "valid_ticket",
                "requested_by": "backend",
                "requested_at": "2026-04-29T11:00:00Z",
            }
        )
        result = backend.send_ramp_command(
            {
                "command_id": "cmd-004",
                "ramp_id": "R-IN-01",
                "action": "reset",
                "reason": "operator_reset",
                "requested_by": "backend",
                "requested_at": "2026-04-29T11:02:00Z",
            }
        )

        self.assertEqual(result["command"]["action"], RampAction.RESET.value)
        self.assertEqual(result["command"]["state"], RampStatus.CLOSED.value)
        self.assertEqual(backend.get_ramp("R-IN-01").status, RampStatus.CLOSED)

    def test_invalid_payload_is_rejected(self):
        backend = ParkingBackend()

        with self.assertRaises(ValueError):
            backend.ingest_sensor_event(
                {
                    "event_id": "evt-005",
                    "sensor_id": "sensor-a1",
                    "slot_id": "A-001",
                    "status": "busy",
                    "confidence": 1,
                    "observed_at": "2026-04-29T11:00:00Z",
                }
            )


if __name__ == "__main__":
    unittest.main()
