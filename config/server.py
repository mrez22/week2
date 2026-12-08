import asyncio
import logging

import uvicorn
from fastapi import FastAPI

from config import Config
from controller.tcp import TcpController
from controller.tracking import router_tracking

logger = logging.getLogger("device-hub")


class Server:
    """Menjalankan TCP server (tracker, default :50000) dan REST API (FastAPI/uvicorn, default :8000)."""

    def begin(self):
        app = FastAPI(title="Device Hub")
        app.include_router(router_tracking, prefix="/api/tracking", tags=["tracking"])

        config = uvicorn.Config(app, host=Config.API_HOST, port=Config.API_PORT)
        self._api = uvicorn.Server(config)
        self._tcp_controller = TcpController()
        self._tcp = None

    async def start(self):
        self._tcp = await asyncio.start_server(
            self._tcp_controller.handle, Config.TCP_HOST, Config.TCP_PORT
        )
        logger.info("TCP listening on %s:%s", Config.TCP_HOST, Config.TCP_PORT)
        try:
            await self._api.serve()
        finally:
            await self.stop()

    async def stop(self):
        if self._tcp is None:
            return
        self._tcp.close()
        await self._tcp_controller.close_all()  # tutup koneksi tracker supaya wait_closed tidak menggantung
        await self._tcp.wait_closed()
        self._tcp = None
