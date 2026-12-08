import unittest
from datetime import datetime, timezone

from protocol.teltonika import (
    CRCError,
    ProtocolError,
    UnsupportedCodec,
    crc16,
    decode_frame,
    parse_imei,
)
from tools.packet_builder import build_packet, build_record

# Contoh resmi dari Teltonika Wiki (Codec 8)
WIKI_CODEC8_1REC = (
    "000000000000003608010000016B40D8EA30010000000000000000000000000000000105021503010101425E0F01F1"
    "0000601A014E0000000000000000010000C7CF"
)
WIKI_CODEC8_2REC = (
    "000000000000004308020000016B40D57B480100000000000000000000000000000001010101000000000000016B40"
    "D5C198010000000000000000000000000000000101010101000000020000252C"
)

TS = 1_700_000_000_123  # ms


class ProtocolTest(unittest.TestCase):
    def test_wiki_codec8_single_record(self):
        packet = decode_frame(bytes.fromhex(WIKI_CODEC8_1REC))
        self.assertEqual(packet.codec_id, 0x08)
        self.assertEqual(len(packet.records), 1)
        rec = packet.records[0]
        self.assertEqual(rec.io, {0x15: 3, 0x01: 1, 0x42: 0x5E0F, 0xF1: 0x601A, 0x4E: 0})
        self.assertEqual(rec.timestamp, datetime(2019, 6, 10, 10, 4, 46, tzinfo=timezone.utc))

    def test_wiki_codec8_two_records(self):
        packet = decode_frame(bytes.fromhex(WIKI_CODEC8_2REC))
        self.assertEqual([r.io for r in packet.records], [{1: 0}, {1: 1}])

    def test_codec8e_roundtrip_with_negative_coordinates_and_nx(self):
        io = {239: 1, 240: 1, 21: 4, 66: 12480, 67: 4120, 16: 152340, 449: 7200}
        rec = build_record(
            0x8E, ts_ms=TS, lat=-7.7004, lon=110.6013, alt=165, angle=270, sats=9, speed=42,
            io=io, nx={10000: b"\x01\x02\x03"}, event_io_id=239, priority=1,
        )
        packet = decode_frame(build_packet(0x8E, [rec]))
        r = packet.records[0]
        self.assertAlmostEqual(r.latitude, -7.7004, places=6)
        self.assertAlmostEqual(r.longitude, 110.6013, places=6)
        self.assertEqual((r.altitude, r.angle, r.satellites, r.speed), (165, 270, 9, 42))
        self.assertEqual(r.event_io_id, 239)
        self.assertEqual(r.timestamp.timestamp(), TS / 1000)
        self.assertEqual(r.io, {**io, 10000: 0x010203})

    def test_codec8_multiple_records(self):
        recs = [build_record(0x08, ts_ms=TS + i, lat=-6.2, lon=106.8, io={239: i % 2}) for i in range(5)]
        packet = decode_frame(build_packet(0x08, recs))
        self.assertEqual(len(packet.records), 5)

    def test_bad_crc(self):
        frame = bytearray(build_packet(0x08, [build_record(0x08, ts_ms=TS, lat=1, lon=1)]))
        frame[-1] ^= 0xFF
        with self.assertRaises(CRCError):
            decode_frame(bytes(frame))

    def test_unsupported_codec(self):
        with self.assertRaises(UnsupportedCodec):
            decode_frame(build_packet(0x0C, []))

    def test_truncated_record(self):
        good = build_record(0x08, ts_ms=TS, lat=1, lon=1)
        with self.assertRaises(ProtocolError):
            decode_frame(build_packet(0x08, [good[:-3]]))

    def test_crc16_known_value(self):
        self.assertEqual(crc16(b"123456789"), 0xBB3D)  # check value CRC-16/ARC

    def test_imei(self):
        self.assertEqual(parse_imei(b"356307042441013"), "356307042441013")
        for bad in (b"12345", b"35630704244101x", b"\xff" * 15):
            with self.assertRaises(ProtocolError):
                parse_imei(bad)


if __name__ == "__main__":
    unittest.main()
