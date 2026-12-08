-- CreateTable
CREATE TABLE "tracking" (
    "id" INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    "imei" TEXT NOT NULL,
    "device_time" DATETIME NOT NULL,
    "latitude" REAL NOT NULL,
    "longitude" REAL NOT NULL,
    "altitude" INTEGER NOT NULL,
    "angle" INTEGER NOT NULL,
    "speed" INTEGER NOT NULL,
    "odometer" BIGINT,
    "hourmeter" REAL,
    "battery_voltage" INTEGER,
    "power_input" INTEGER,
    "operate_status" INTEGER,
    "gsm_signal" INTEGER,
    "ignition_on_counter" BIGINT,
    "created_at" DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- CreateIndex
CREATE INDEX "tracking_imei_device_time_idx" ON "tracking"("imei", "device_time");

-- CreateIndex
CREATE UNIQUE INDEX "tracking_imei_device_time_key" ON "tracking"("imei", "device_time");
