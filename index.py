import asyncio
import logging

from config import Config
from config.database import db_connector
from config.server import Server

logging.basicConfig(
    level=Config.LOG_LEVEL,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


async def main():
    await db_connector.connect()
    server = Server()
    server.begin()
    try:
        await server.start()
    finally:
        await db_connector.disconnect()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
