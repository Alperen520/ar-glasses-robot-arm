"""
imu_serial_bridge.py
--------------------------------------------------------------------
Gözlüğün IMU açılarını (Roll/Pitch/Yaw) okur, güvenli servo aralıklarına
ölçekler ve ESP32'ye USB seri porttan "B.. S.. E..\n" komutları gönderir.

Zincir:
    AR gözlük → Rust read_sensors (JSON) → bu dosya (AHRS + mapping) → ESP32 → servolar

imu_orientation.py'nin AHRS mantığının aynısını kullanır; tek fark, ekrana
yazmak yerine açıları robot koluna gönderir.

EŞLEME:
    Yaw   (sağa/sola çevir)  → Base   (taban)   20..160°
    Pitch (yukarı/aşağı bak)  → Shoulder (omuz)  100..140°
    Roll  (sağa/sola eğ)      → Elbow  (dirsek)  40..90°

TUŞLAR:
    Z = mevcut kafa pozunu sıfır (nötr) kabul et
    R = AHRS resetle (gözlüğü sabit tut)
    Ctrl+C = çık

KULLANIM:
    1) ESP32'yi USB ile bağla, robot_imu_control.ino'yu yükle.
    2) pip install pyserial imufusion numpy
    3) Portu bul:  ls /dev/cu.*    (örn: /dev/cu.usbserial-0001)
    4) python3 imu_serial_bridge.py /dev/cu.usbserial-0001
       (port verilmezse otomatik bulmaya çalışır)
"""

import subprocess
import json
import os
import sys
import time
import termios
import tty
import select
import glob
import numpy as np
import imufusion
import serial

# ar-drivers-rs bu scriptle aynı klasörde (imu parçası içinde)
RUST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ar-drivers-rs")
SAMPLE_RATE = 200  # Hz
BAUD = 115200

# --- Servo güvenli aralıkları (ESP32 firmware ile AYNI olmalı) ---
BASE_MIN, BASE_START, BASE_MAX = 20, 90, 160
SHOULDER_MIN, SHOULDER_START, SHOULDER_MAX = 90, 90, 150
ELBOW_MIN, ELBOW_START, ELBOW_MAX = 50, 90, 100

# --- Kafa açısı giriş aralıkları (derece). Bu aralıkta hareket ettikçe
#     servo MIN..MAX arasında gezsin. Çok hassas/az gelirse bu sayıları değiştir. ---
YAW_RANGE   = 60.0   # ±60° kafa çevirme → base MIN..MAX
PITCH_RANGE = 45.0   # ±45° yukarı/aşağı → shoulder MIN..MAX
ROLL_RANGE  = 45.0   # ±45° eğme         → elbow MIN..MAX

SEND_INTERVAL = 0.02   # saniyede ~50 komut gönder (ESP32 kaldırır)


def find_port():
    """Komut satırında port verilmemişse ESP32'yi otomatik bulmaya çalış."""
    if len(sys.argv) > 1:
        return sys.argv[1]
    candidates = (glob.glob("/dev/cu.usbserial*") +
                  glob.glob("/dev/cu.SLAB_USBtoUART*") +
                  glob.glob("/dev/cu.wchusbserial*"))
    if not candidates:
        print("HATA: ESP32 portu bulunamadı. Şununla portu ver:")
        print("      python3 imu_serial_bridge.py /dev/cu.usbserial-XXXX")
        print("Mevcut portlar:", glob.glob("/dev/cu.*"))
        sys.exit(1)
    return candidates[0]


def remap(v):
    # imu_orientation.py ile birebir aynı eksen eşlemesi.
    return np.array([-v[2], -v[0], v[1]], dtype=np.float64)


def scale(angle, in_range, out_min, out_max):
    """Kafa açısını (-in_range..+in_range) servo (out_min..out_max) aralığına çevir + clamp."""
    norm = max(-1.0, min(1.0, angle / in_range))   # -1..1, sınır dışı kırpılır
    return int(round(out_min + (norm + 1.0) * 0.5 * (out_max - out_min)))


def key_pressed():
    return select.select([sys.stdin], [], [], 0)[0] != []


def main():
    port = find_port()
    print(f"ESP32 portu: {port}")
    try:
        ser = serial.Serial(port, BAUD, timeout=0)
    except serial.SerialException as e:
        print(f"HATA: port açılamadı: {e}")
        sys.exit(1)

    time.sleep(2.0)  # ESP32 reset olur, açılışını bekle

    proc = subprocess.Popen(
        ["cargo", "run", "--no-default-features",
         "--features", "nreal rusb", "--example", "read_sensors"],
        cwd=RUST_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
    )

    ahrs = imufusion.Ahrs()
    ahrs.settings = imufusion.Settings(
        imufusion.CONVENTION_NWU,
        0.5, 2000, 90, 90, 5 * SAMPLE_RATE,
    )
    offset = imufusion.Offset(SAMPLE_RATE)

    last_ts = None
    last_send = 0.0
    ref_euler = None

    print("IMU başlatılıyor... (gözlüğü sabit tutun, 3 sn kalibre)")
    print("[Z = sıfırla | R = AHRS reset | Ctrl+C = çıkış]\n")

    old_settings = termios.tcgetattr(sys.stdin)
    tty.setcbreak(sys.stdin.fileno())

    try:
        for line in proc.stdout:
            if key_pressed():
                ch = sys.stdin.read(1)
                if ch.lower() == 'r':
                    ahrs.reset()
                    offset = imufusion.Offset(SAMPLE_RATE)
                    last_ts = None
                    ref_euler = None
                    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
                    print("\nAHRS resetlendi, gözlüğü sabit tutun...")
                    tty.setcbreak(sys.stdin.fileno())
                    continue
                elif ch.lower() == 'z':
                    ref_euler = ahrs.quaternion.to_euler().copy()

            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue

            ts = d["ts"]
            dt = (ts - last_ts) / 1e6 if last_ts is not None else 1.0 / SAMPLE_RATE
            dt = max(0.0001, min(0.05, dt))
            last_ts = ts

            gyro_dps = np.degrees(remap(d["gyro"]))
            gyro_dps = offset.update(gyro_dps)
            acc = remap(d["acc"]) / 9.81

            if "mag" in d:
                ahrs.update(gyro_dps, acc, np.array(d["mag"], dtype=np.float64), dt)
            else:
                ahrs.update_no_magnetometer(gyro_dps, acc, dt)

            flags = ahrs.flags
            euler_abs = ahrs.quaternion.to_euler()

            if ref_euler is None and not flags.initialising:
                ref_euler = euler_abs.copy()

            if ref_euler is None:
                continue  # kalibrasyon bitene kadar komut gönderme

            e = euler_abs - ref_euler
            e = (e + 180.0) % 360.0 - 180.0
            roll, pitch, yaw = e[0], e[1], e[2]

            base_a     = scale(-yaw,  YAW_RANGE,   BASE_MIN,     BASE_MAX)  # ters yön düzeltildi
            shoulder_a = scale(pitch, PITCH_RANGE, SHOULDER_MIN, SHOULDER_MAX)
            elbow_a    = scale(-roll, ROLL_RANGE,  ELBOW_MIN,    ELBOW_MAX)  # ters yön düzeltildi

            now = time.time()
            if now - last_send >= SEND_INTERVAL:
                last_send = now
                cmd = f"B{base_a} S{shoulder_a} E{elbow_a}\n"
                ser.write(cmd.encode())
                print(f"\rYaw{yaw:+6.1f} Pitch{pitch:+6.1f} Roll{roll:+6.1f}  ->  "
                      f"B{base_a:3d} S{shoulder_a:3d} E{elbow_a:3d}   ",
                      end="", flush=True)

    except KeyboardInterrupt:
        pass
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
        proc.terminate()
        # Çıkarken kolu nötr poza al
        try:
            ser.write(f"B{BASE_START} S{SHOULDER_START} E{ELBOW_START}\n".encode())
            time.sleep(0.1)
            ser.close()
        except Exception:
            pass
        print("\nDurduruldu.")


if __name__ == "__main__":
    main()
