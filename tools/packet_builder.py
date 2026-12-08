"""Pembangun paket Codec 8 / 8E untuk test & simulator (tanpa perlu hardware)."""
import struct
from typing import Dict, List, Optional

from protocol.teltonika import CODEC_8, CODEC_8E, crc16

# Ukuran nilai (byte) AVL ID FMB920 yang dipakai project ini
IO_SIZES = {239: 1, 240: 1, 21: 1, 66: 2, 67: 2, 16: 4, 449: 4}


def _size_for(io_id: int, value: int) -> int:
    if io_id in IO_SIZES:
        return IO_SIZES[io_id]
    for size in (1, 2, 4, 8):
        if value < 1 << (8 * size):
            return size
    raise ValueError("value too large")


def build_record(
    codec_id: int,
    *,
    ts_ms: int,
    lat: float,
    lon: float,
    alt: int = 0,
    angle: int = 0,
    sats: int = 8,
    speed: int = 0,
    io: Optional[Dict[int, int]] = None,
    nx: Optional[Dict[int, bytes]] = None,  # hanya Codec 8E
    priority: int = 0,
    event_io_id: int = 0,
) -> bytes:
    extended = codec_id == CODEC_8E
    id_fmt = ">H" if extended else ">B"
    cnt_fmt = ">H" if extended else ">B"
    io = io or {}
    nx = nx or {}

    out = struct.pack(">QB", ts_ms, priority)
    out += struct.pack(">iihHBH", round(lon * 1e7), round(lat * 1e7), alt, angle, sats, speed)
    out += struct.pack(id_fmt, event_io_id)
    out += struct.pack(cnt_fmt, len(io) + len(nx))

    for size in (1, 2, 4, 8):
        group = [(i, v) for i, v in io.items() if _size_for(i, v) == size]
        out += struct.pack(cnt_fmt, len(group))
        for io_id, value in group:
            out += struct.pack(id_fmt, io_id) + value.to_bytes(size, "big")

    if extended:
        out += struct.pack(">H", len(nx))
        for io_id, raw in nx.items():
            out += struct.pack(">HH", io_id, len(raw)) + raw
    return out


def build_packet(codec_id: int, records: List[bytes]) -> bytes:
    data = bytes([codec_id, len(records)]) + b"".join(records) + bytes([len(records)])
    return b"\x00\x00\x00\x00" + struct.pack(">I", len(data)) + data + struct.pack(">I", crc16(data))


def build_login(imei: str) -> bytes:
    raw = imei.encode("ascii")
    return struct.pack(">H", len(raw)) + raw
