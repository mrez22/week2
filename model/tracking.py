from datetime import datetime
from typing import Optional

from prisma.models import tracking
from pydantic import BaseModel


class DataTracking(BaseModel):
    """Satu baris tabel `tracking` (satu kolom per parameter)."""

    imei: str
    device_time: datetime
    latitude: float
    longitude: float
    altitude: int
    angle: int
    speed: int
    odometer: Optional[int] = None  # meter
    hourmeter: Optional[float] = None  # jam
    battery_voltage: Optional[int] = None  # mV
    power_input: Optional[int] = None  # mV
    operate_status: Optional[int] = None
    gsm_signal: Optional[int] = None
    ignition_on_counter: Optional[int] = None  # detik


ResultTracking = tracking
