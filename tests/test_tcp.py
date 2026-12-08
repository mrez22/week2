import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from config import Config
from controller.tcp import TcpController
from tools.packet_builder import build_login, build_packet, build_record

IMEI = "356307042441013"
TS = 1_700_000_000_000


class TcpControllerTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.controller = TcpController()
        self.server = await asyncio.start_server(self.controller.handle, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]

    async def asyncTearDown(self):
        self.server.close()
        await self.controller.close_all()
        await self.server.wait_closed()

    async def connect(self):
        return await asyncio.open_connection("127.0.0.1", self.port)

    def packet(self, codec, n=2):
        recs = [
            build_record(codec, ts_ms=TS + i * 1000, lat=-7.7, lon=110.6, io={239: 1, 16: 1000 + i})
            for i in range(n)
        ]
        return build_packet(codec, recs)

    async def test_login_and_codec8e_packet_acked_and_stored(self):
        with patch("service.tracking.DBTracking.save_many", new=AsyncMock(side_effect=lambda rows: len(rows))) as save:
            reader, writer = await self.connect()
            writer.write(build_login(IMEI))
            self.assertEqual(await reader.readexactly(1), b"\x01")

            writer.write(self.packet(0x8E, 3))
            self.assertEqual(int.from_bytes(await reader.readexactly(4), "big"), 3)

            # paket kedua di koneksi yang sama, Codec 8
            writer.write(self.packet(0x08, 2))
            self.assertEqual(int.from_bytes(await reader.readexactly(4), "big"), 2)
            writer.close()

            self.assertEqual(save.await_count, 2)
            rows = save.await_args_list[0].args[0]
            self.assertEqual([r.imei for r in rows], [IMEI] * 3)
            self.assertEqual(rows[0].odometer, 1000)

    async def test_bad_crc_gets_ack_zero_and_nothing_stored(self):
        with patch("service.tracking.DBTracking.save_many", new=AsyncMock()) as save:
            reader, writer = await self.connect()
            writer.write(build_login(IMEI))
            await reader.readexactly(1)

            frame = bytearray(self.packet(0x08))
            frame[-1] ^= 0xFF
            writer.write(bytes(frame))
            self.assertEqual(int.from_bytes(await reader.readexactly(4), "big"), 0)
            save.assert_not_awaited()
            writer.close()

    async def test_database_failure_gets_ack_zero(self):
        with patch("service.tracking.DBTracking.save_many", new=AsyncMock(side_effect=RuntimeError("db down"))):
            reader, writer = await self.connect()
            writer.write(build_login(IMEI))
            await reader.readexactly(1)
            writer.write(self.packet(0x8E))
            self.assertEqual(int.from_bytes(await reader.readexactly(4), "big"), 0)
            writer.close()

    async def test_imei_not_in_whitelist_is_rejected(self):
        with patch.object(Config, "ALLOWED_IMEIS", {"111111111111111"}):
            reader, writer = await self.connect()
            writer.write(build_login(IMEI))
            self.assertEqual(await reader.readexactly(1), b"\x00")
            writer.close()


if __name__ == "__main__":
    unittest.main()
