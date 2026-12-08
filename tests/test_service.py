import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from config import Config
from protocol.teltonika import AVLRecord
from service.tracking import TrackingService


def make_record(io):
    return AVLRecord(
        timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc), priority=0,
        latitude=-7.7, longitude=110.6, altitude=160, angle=45, satellites=9, speed=30,
        event_io_id=0, io=io,
    )


class ServiceMappingTest(unittest.TestCase):
    def test_all_columns_mapped(self):
        rec = make_record({239: 1, 240: 1, 21: 4, 66: 12480, 67: 4120, 16: 152340, 449: 7200})
        row = TrackingService.to_data("356307042441013", rec)
        self.assertEqual(row.imei, "356307042441013")
        self.assertEqual((row.latitude, row.longitude, row.altitude, row.angle, row.speed),
                         (-7.7, 110.6, 160, 45, 30))
        self.assertEqual(row.odometer, 152340)
        self.assertEqual(row.battery_voltage, 4120)
        self.assertEqual(row.power_input, 12480)
        self.assertEqual(row.operate_status, 1)
        self.assertEqual(row.gsm_signal, 4)
        self.assertEqual(row.ignition_on_counter, 7200)
        self.assertEqual(row.hourmeter, 2.0)  # 7200 s / 3600

    def test_missing_io_becomes_none(self):
        row = TrackingService.to_data("356307042441013", make_record({}))
        self.assertIsNone(row.odometer)
        self.assertIsNone(row.hourmeter)
        self.assertIsNone(row.ignition_on_counter)

    def test_dedicated_hourmeter_io(self):
        with patch.object(Config, "IO_HOURMETER", 102), patch.object(Config, "HOURMETER_DIVISOR", 60.0):
            row = TrackingService.to_data("356307042441013", make_record({102: 90, 449: 7200}))
        self.assertEqual(row.hourmeter, 1.5)  # 90 menit
        self.assertEqual(row.ignition_on_counter, 7200)


if __name__ == "__main__":
    unittest.main()
