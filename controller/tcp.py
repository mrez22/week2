import asyncio
import contextlib
import logging
from typing import Set

from config import Config
from protocol.teltonika import ProtocolError, UnsupportedCodec, decode_data_field, parse_imei
from service.tracking import TrackingService

logger = logging.getLogger("device-hub.tcp")

PREAMBLE = b"\x00\x00\x00\x00"
MAX_DATA_LENGTH = 8192  # batas wajar; melindungi port publik dari panjang paket palsu


class TcpController:
    """Menangani koneksi TCP dari tracker Teltonika (login IMEI -> paket AVL -> ACK)."""

    def __init__(self):
        self._writers: Set[asyncio.StreamWriter] = set()

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        peer = writer.get_extra_info("peername")
        self._writers.add(writer)
        logger.info("connection from %s", peer)
        try:
            imei = await self._handshake(reader, writer)
            if imei is None:
                return
            logger.info("device %s logged in (%s)", imei, peer)
            while True:
                await self._receive(imei, reader, writer)
        except asyncio.IncompleteReadError:
            logger.info("%s disconnected", peer)
        except asyncio.TimeoutError:
            logger.warning("%s idle for %ss, closing", peer, Config.TCP_IDLE_TIMEOUT)
        except ProtocolError as err:
            logger.warning("%s protocol error: %s", peer, err)
        except ConnectionError as err:
            logger.info("%s connection error: %s", peer, err)
        except Exception:
            logger.exception("%s unexpected error", peer)
        finally:
            self._writers.discard(writer)
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    async def close_all(self):
        for writer in list(self._writers):
            writer.close()

    # ---------------------------------------------------------------- internals
    async def _read(self, reader: asyncio.StreamReader, n: int) -> bytes:
        return await asyncio.wait_for(reader.readexactly(n), Config.TCP_IDLE_TIMEOUT)

    async def _handshake(self, reader, writer):
        length = int.from_bytes(await self._read(reader, 2), "big")
        if length != 15:
            raise ProtocolError(f"invalid IMEI length {length}")
        imei = parse_imei(await self._read(reader, length))

        if not TrackingService.is_allowed(imei):
            logger.warning("IMEI %s rejected (not in ALLOWED_IMEIS)", imei)
            await self._send(writer, b"\x00")
            return None
        await self._send(writer, b"\x01")
        return imei

    async def _receive(self, imei, reader, writer):
        if await self._read(reader, 4) != PREAMBLE:
            raise ProtocolError("invalid preamble")
        length = int.from_bytes(await self._read(reader, 4), "big")
        if not 0 < length <= MAX_DATA_LENGTH:
            raise ProtocolError(f"invalid data length {length}")
        data = await self._read(reader, length)
        crc = int.from_bytes(await self._read(reader, 4), "big")

        try:
            packet = decode_data_field(data, crc)
        except UnsupportedCodec as err:
            logger.warning("%s: %s (ignored, no ACK)", imei, err)
            return
        except ProtocolError as err:
            logger.warning("%s: bad packet (%s), sending ACK 0 so device retransmits", imei, err)
            await self._ack(writer, 0)
            return

        try:
            saved = await TrackingService.save_packet(imei, packet)
        except Exception:
            logger.exception("%s: failed to store %d records", imei, len(packet.records))
            saved = 0  # ACK 0 -> tracker mengirim ulang paket yang sama

        logger.info("%s: %d/%d records stored (codec 0x%02X)", imei, saved, len(packet.records), packet.codec_id)
        await self._ack(writer, saved)

    async def _ack(self, writer, count: int):
        await self._send(writer, count.to_bytes(4, "big"))

    @staticmethod
    async def _send(writer, payload: bytes):
        writer.write(payload)
        await writer.drain()
