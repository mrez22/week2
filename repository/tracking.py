from typing import List, Optional

from config.database import db_connector
from model.tracking import DataTracking, ResultTracking


class DBTracking:
    @staticmethod
    async def save_many(rows: List[DataTracking]) -> int:
        """Simpan semua record dalam satu transaksi (all-or-nothing).

        Upsert pada (imei, device_time) supaya retransmisi dari tracker tidak menggandakan baris.
        """
        if not rows:
            return 0
        async with db_connector.db.tx() as tx:
            for row in rows:
                await tx.tracking.upsert(
                    where={"imei_device_time": {"imei": row.imei, "device_time": row.device_time}},
                    data={"create": row.model_dump(), "update": {}},
                )
        return len(rows)

    @staticmethod
    async def get_latest(imei: str) -> Optional[ResultTracking]:
        return await db_connector.db.tracking.find_first(
            where={"imei": imei}, order={"device_time": "desc"}
        )

    @staticmethod
    async def get_many(imei: Optional[str], limit: int) -> List[ResultTracking]:
        where = {"imei": imei} if imei else {}
        return await db_connector.db.tracking.find_many(
            where=where, order={"device_time": "desc"}, take=limit
        )
