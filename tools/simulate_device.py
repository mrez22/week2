"""Simulator FMB920: kirim login IMEI + paket Codec 8/8E ke Device Hub.

    python -m tools.simulate_device --imei 356307042441013 --codec 8e --records 3
"""
import argparse
import socket
import time

from tools.packet_builder import build_login, build_packet, build_record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=50000)
    ap.add_argument("--imei", default="356307042441013")
    ap.add_argument("--codec", choices=["8", "8e"], default="8e")
    ap.add_argument("--records", type=int, default=3)
    args = ap.parse_args()

    codec_id = 0x8E if args.codec == "8e" else 0x08
    now_ms = int(time.time() * 1000)

    records = [
        build_record(
            codec_id,
            ts_ms=now_ms - (args.records - i) * 10_000,
            lat=-7.7004 + i * 0.0001,  # sekitar Klaten
            lon=110.6013 + i * 0.0001,
            alt=165,
            angle=90 + i,
            sats=9,
            speed=30 + i,
            io={
                239: 1,  # ignition
                240: 1,  # movement
                21: 4,  # gsm signal
                66: 12480,  # external voltage mV
                67: 4120,  # battery voltage mV
                16: 152340 + i * 80,  # total odometer m
                449: 7200 + i * 10,  # ignition on counter s
            },
        )
        for i in range(args.records)
    ]

    with socket.create_connection((args.host, args.port), timeout=10) as s:
        s.sendall(build_login(args.imei))
        print("login ack :", s.recv(1).hex())
        s.sendall(build_packet(codec_id, records))
        print("data ack  :", int.from_bytes(s.recv(4), "big"), "of", args.records, "records")


if __name__ == "__main__":
    main()
