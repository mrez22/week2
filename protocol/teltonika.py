"""Parser protokol Teltonika (Codec 8 & Codec 8 Extended) via TCP.

Layer ini murni parsing: tidak tahu soal database maupun FastAPI.

Alur paket dari tracker:
  1. Login   : [2 byte panjang][IMEI ASCII]          -> server balas 0x01 (terima) / 0x00 (tolak)
  2. AVL data: [00 00 00 00][4 byte panjang data][data field][4 byte CRC-16]
               server balas 4 byte = jumlah record yang diterima

  data field = codec id | jumlah record | record * N | jumlah record (lagi)
"""
import struct
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List

CODEC_8 = 0x08
CODEC_8E = 0x8E


class ProtocolError(Exception):
    """Paket rusak / tidak sesuai spesifikasi."""


class CRCError(ProtocolError):
    pass


class UnsupportedCodec(ProtocolError):
    def __init__(self, codec_id: int):
        super().__init__(f"unsupported codec 0x{codec_id:02X}")
        self.codec_id = codec_id


@dataclass
class AVLRecord:
    timestamp: datetime  # UTC
    priority: int
    latitude: float
    longitude: float
    altitude: int  # meter
    angle: int  # derajat
    satellites: int
    speed: int  # km/h
    event_io_id: int
    # io_id -> nilai integer unsigned (big-endian). Elemen NX (Codec 8E) juga dikonversi ke int.
    io: Dict[int, int] = field(default_factory=dict)


@dataclass
class AVLPacket:
    codec_id: int
    records: List[AVLRecord]


def crc16(data: bytes) -> int:
    """CRC-16/IBM (ARC): poly 0xA001, init 0x0000, dihitung atas data field."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


class _Reader:
    def __init__(self, data: bytes):
        self._data = data
        self._pos = 0

    def remaining(self) -> int:
        return len(self._data) - self._pos

    def take(self, n: int) -> bytes:
        if n < 0 or self._pos + n > len(self._data):
            raise ProtocolError("unexpected end of data")
        chunk = self._data[self._pos : self._pos + n]
        self._pos += n
        return chunk

    def u8(self) -> int:
        return self.take(1)[0]

    def u16(self) -> int:
        return struct.unpack(">H", self.take(2))[0]

    def u64(self) -> int:
        return struct.unpack(">Q", self.take(8))[0]

    def i16(self) -> int:
        return struct.unpack(">h", self.take(2))[0]

    def i32(self) -> int:
        return struct.unpack(">i", self.take(4))[0]


def parse_imei(payload: bytes) -> str:
    try:
        imei = payload.decode("ascii")
    except UnicodeDecodeError as err:
        raise ProtocolError("IMEI is not ASCII") from err
    if not (imei.isdigit() and len(imei) == 15):
        raise ProtocolError(f"invalid IMEI {imei!r}")
    return imei


def _parse_record(r: _Reader, codec_id: int) -> AVLRecord:
    extended = codec_id == CODEC_8E
    read_id = r.u16 if extended else r.u8  # lebar IO id & counter: 2 byte (8E) / 1 byte (8)
    read_count = r.u16 if extended else r.u8

    timestamp_ms = r.u64()
    priority = r.u8()

    # GPS element (15 byte). Lat/lon: signed int32 (two's complement) x 10^-7 derajat.
    longitude = r.i32() / 1e7
    latitude = r.i32() / 1e7
    altitude = r.i16()
    angle = r.u16()
    satellites = r.u8()
    speed = r.u16()

    event_io_id = read_id()
    declared_total = read_count()

    io: Dict[int, int] = {}
    counted = 0
    for value_size in (1, 2, 4, 8):
        for _ in range(read_count()):
            io_id = read_id()
            io[io_id] = int.from_bytes(r.take(value_size), "big")
            counted += 1

    if extended:  # NX: elemen dengan panjang variabel
        for _ in range(r.u16()):
            io_id = r.u16()
            length = r.u16()
            io[io_id] = int.from_bytes(r.take(length), "big")
            counted += 1

    if counted != declared_total:
        raise ProtocolError(f"IO count mismatch: declared {declared_total}, got {counted}")

    return AVLRecord(
        timestamp=datetime.fromtimestamp(timestamp_ms // 1000, tz=timezone.utc).replace(
            microsecond=(timestamp_ms % 1000) * 1000
        ),
        priority=priority,
        latitude=latitude,
        longitude=longitude,
        altitude=altitude,
        angle=angle,
        satellites=satellites,
        speed=speed,
        event_io_id=event_io_id,
        io=io,
    )


def parse_data_field(data: bytes) -> AVLPacket:
    """Parse 'data field' (codec id ... jumlah record kedua)."""
    r = _Reader(data)
    codec_id = r.u8()
    if codec_id not in (CODEC_8, CODEC_8E):
        raise UnsupportedCodec(codec_id)

    count_first = r.u8()
    records = [_parse_record(r, codec_id) for _ in range(count_first)]
    count_second = r.u8()

    if count_first != count_second:
        raise ProtocolError(f"record count mismatch: {count_first} != {count_second}")
    if r.remaining():
        raise ProtocolError(f"{r.remaining()} unexpected trailing bytes")
    return AVLPacket(codec_id=codec_id, records=records)


def decode_data_field(data: bytes, crc: int) -> AVLPacket:
    """Verifikasi CRC lalu parse."""
    calculated = crc16(data)
    if calculated != crc:
        raise CRCError(f"CRC mismatch: packet 0x{crc:08X}, calculated 0x{calculated:04X}")
    return parse_data_field(data)


def decode_frame(frame: bytes) -> AVLPacket:
    """Decode paket TCP utuh (preamble + panjang + data field + CRC). Dipakai di test/tools."""
    if len(frame) < 12 or frame[:4] != b"\x00\x00\x00\x00":
        raise ProtocolError("invalid preamble")
    length = int.from_bytes(frame[4:8], "big")
    if len(frame) != 8 + length + 4:
        raise ProtocolError("frame length mismatch")
    return decode_data_field(frame[8 : 8 + length], int.from_bytes(frame[8 + length :], "big"))
