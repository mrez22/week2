import os
from typing import Optional, Set

from dotenv import load_dotenv

load_dotenv(override=True)


def _int_or_none(name: str, default: Optional[int]) -> Optional[int]:
    """Env tidak ada -> default. Env ada tapi kosong -> None."""
    raw = os.getenv(name)
    if raw is None:
        return default
    raw = raw.strip()
    return int(raw) if raw else None


def _imei_set(name: str) -> Set[str]:
    return {i.strip() for i in os.getenv(name, "").split(",") if i.strip()}


class Config:
    # TCP (tracker)
    TCP_HOST = os.getenv("TCP_HOST", "0.0.0.0")
    TCP_PORT = int(os.getenv("TCP_PORT", "50000"))
    TCP_IDLE_TIMEOUT = int(os.getenv("TCP_IDLE_TIMEOUT", "300"))
    ALLOWED_IMEIS = _imei_set("ALLOWED_IMEIS")

    # REST API
    API_HOST = os.getenv("API_HOST", "0.0.0.0")
    API_PORT = int(os.getenv("API_PORT", "8000"))

    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

    # Mapping AVL IO ID -> kolom database
    IO_ODOMETER = _int_or_none("IO_ODOMETER", 16)
    IO_BATTERY_VOLTAGE = _int_or_none("IO_BATTERY_VOLTAGE", 67)
    IO_POWER_INPUT = _int_or_none("IO_POWER_INPUT", 66)
    IO_OPERATE_STATUS = _int_or_none("IO_OPERATE_STATUS", 240)
    IO_GSM_SIGNAL = _int_or_none("IO_GSM_SIGNAL", 21)
    IO_IGNITION_ON_COUNTER = _int_or_none("IO_IGNITION_ON_COUNTER", 449)
    IO_HOURMETER = _int_or_none("IO_HOURMETER", None)
    HOURMETER_DIVISOR = float(os.getenv("HOURMETER_DIVISOR", "3600"))
