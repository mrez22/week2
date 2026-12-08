from typing import List, Optional

from config import Config
from model.tracking import DataTracking, ResultTracking
from protocol.teltonika import AVLPacket, AVLRecord
from repository.tracking import DBTracking


class TrackingService:
    @staticmethod
    def is_allowed(imei: str) -> bool:
        return not Config.ALLOWED_IMEIS or imei in Config.ALLOWED_IMEIS

    @staticmethod
    def to_data(imei: str, record: AVLRecord) -> DataTracking:
        """Petakan satu AVL record ke kolom database memakai mapping IO ID di Config."""
        io = record.io

        def pick(io_id: Optional[int]) -> Optional[int]:
            return io.get(io_id) if io_id is not None else None

        ignition_on_counter = pick(Config.IO_IGNITION_ON_COUNTER)

        # Hourmeter: pakai IO khusus bila dikonfigurasi, jika tidak turunkan dari Ignition On Counter
        hour_raw = pick(Config.IO_HOURMETER) if Config.IO_HOURMETER is not None else ignition_on_counter
        hourmeter = round(hour_raw / Config.HOURMETER_DIVISOR, 3) if hour_raw is not None else None

        return DataTracking(
            imei=imei,
            device_time=record.timestamp,
            latitude=record.latitude,
            longitude=record.longitude,
            altitude=record.altitude,
            angle=record.angle,
            speed=record.speed,
            odometer=pick(Config.IO_ODOMETER),
            hourmeter=hourmeter,
            battery_voltage=pick(Config.IO_BATTERY_VOLTAGE),
            power_input=pick(Config.IO_POWER_INPUT),
            operate_status=pick(Config.IO_OPERATE_STATUS),
            gsm_signal=pick(Config.IO_GSM_SIGNAL),
            ignition_on_counter=ignition_on_counter,
        )

    @staticmethod
    async def save_packet(imei: str, packet: AVLPacket) -> int:
        """Simpan paket AVL, return jumlah record yang tersimpan (dipakai sebagai ACK ke tracker)."""
        rows: List[DataTracking] = [TrackingService.to_data(imei, r) for r in packet.records]
        return await DBTracking.save_many(rows)

    @staticmethod
    async def get_latest(imei: str) -> Optional[ResultTracking]:
        return await DBTracking.get_latest(imei)

    @staticmethod
    async def get_history(imei: Optional[str], limit: int) -> List[ResultTracking]:
        return await DBTracking.get_many(imei, limit)
