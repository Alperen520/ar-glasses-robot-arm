import subprocess
import json
import os
import sys
import time
import math
import termios
import tty
import select
import numpy as np
import imufusion

RUST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ar-drivers-rs")
SAMPLE_RATE = 200  # Hz (Rokid Air yaklaşık 200 Hz gönderir)

proc = subprocess.Popen(
    ["cargo", "run", "--no-default-features",
     "--features", "nreal rusb", "--example", "read_sensors"],
    cwd=RUST_DIR,
    stdout=subprocess.PIPE,
    stderr=subprocess.DEVNULL,
    text=True,
    bufsize=1,
)

# AHRS algoritması — gyro bias otomatik tahmin eder, dinamik harekette
# ivmemetre gürültüsünü reddeder.
ahrs = imufusion.Ahrs()
ahrs.settings = imufusion.Settings(
    imufusion.CONVENTION_NWU,
    0.5,             # gain: 0 = saf gyro, 1 = saf ivmemetre; 0.5 dengeli
    2000,            # gyroscope range (°/s) — cihaz sınırı
    90,              # acceleration rejection (°): yüksek = ivmeölçer neredeyse
                     #   hiç reddedilmez. Pitch/roll yerçekimine bağlı kalır,
                     #   kayma (drift) durur. 10 iken kafa hareketinde tetikleniyordu.
    90,              # magnetic rejection (°): mag yoksa etkisiz
    5 * SAMPLE_RATE, # recovery trigger (5 saniye)
)

offset = imufusion.Offset(SAMPLE_RATE)

def remap(v):
    # Fiziksel sensör eksenlerini imufusion NWU çerçevesine hizala.
    # imu_axis_check.py ile yerçekimi ölçülerek belirlendi:
    #   ileri (X/North) = -a2,  sol (Y/West) = -a0,  yukarı (Z/Up) = +a1
    # Bu eşleme nötr pozu düz (pitch≈roll≈0) yapar → gimbal kilidi olmaz,
    # ve sağ-el sistemini korur (det=+1 → yaw yönü doğru). Bir eksen ters
    # çıkarsa ilgili işareti buradan çevir.
    return np.array([-v[2], -v[0], v[1]], dtype=np.float64)


def key_pressed():
    return select.select([sys.stdin], [], [], 0)[0] != []

last_ts = None
last_print = 0.0
ref_euler = None  # sıfır referansı (nötr pozun [roll,pitch,yaw]'ı). None iken otomatik kurulur.

print("IMU başlatılıyor... (gözlüğü sabit tutun, 3 sn kalibre ediyor)")
print("[Z = mevcut pozu sıfırla | R = AHRS reset | Ctrl+C = çıkış]\n")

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
                ref_euler = ahrs.quaternion.to_euler().copy()  # mevcut pozu sıfır al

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

        gyro_raw = remap(d["gyro"])
        # Sürücü ivmeyi m/s² veriyor (×9.81); imufusion g bekler → geri böl.
        acc      = remap(d["acc"]) / 9.81

        # Gyro'yu rad/s → °/s çevir (imufusion °/s bekler)
        gyro_dps = np.degrees(gyro_raw)

        # Offset: statik gyro bias giderir (otomatik, ek kalibrasyon gerekmez)
        gyro_dps = offset.update(gyro_dps)

        if "mag" in d:
            mag = np.array(d["mag"], dtype=np.float64)
            ahrs.update(gyro_dps, acc, mag, dt)
        else:
            ahrs.update_no_magnetometer(gyro_dps, acc, dt)

        flags = ahrs.flags

        euler_abs = ahrs.quaternion.to_euler()  # mutlak [roll, pitch, yaw], eksenler doğru

        # Kalibrasyon biter bitmez ilk kararlı pozu otomatik sıfır al.
        if ref_euler is None and not flags.initialising:
            ref_euler = euler_abs.copy()

        # Mutlak açıdan referansı çıkar → nötr poz = 0°. Eksenler takas olmaz.
        # Henüz referans yoksa (kalibrasyon sürüyor) ham açıyı göster.
        if ref_euler is not None:
            e = euler_abs - ref_euler
            e = (e + 180.0) % 360.0 - 180.0   # -180..180 sarması (özellikle yaw)
        else:
            e = euler_abs
        roll, pitch, yaw = e[0], e[1], e[2]
        status = ""
        if flags.initialising:
            status = " [kalibre ediliyor...]"
        elif flags.angular_rate_recovery:
            status = " [hızlı hareket]"
        elif flags.acceleration_recovery:
            status = " [ivme düzeltme]"

        now = time.time()
        if now - last_print > 0.1:
            last_print = now
            st = ahrs.internal_states
            acc_mag = float(np.linalg.norm(acc))  # sabitken ~1.0 olmalı
            ign = "ACC-RED!" if st.accelerometer_ignored else "acc-ok"
            diag = f"|acc|={acc_mag:4.2f} accErr={st.acceleration_error:4.1f}° {ign}"
            print(f"\rRoll: {roll:+7.2f}°  Pitch: {pitch:+7.2f}°  Yaw: {yaw:+7.2f}°  {diag}{status:<22}", end="", flush=True)

except KeyboardInterrupt:
    pass
finally:
    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
    proc.terminate()
    print("\nDurduruldu.")
