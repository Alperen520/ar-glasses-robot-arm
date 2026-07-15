import subprocess
import json
import os
import time

RUST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ar-drivers-rs")

proc = subprocess.Popen(
    ["cargo", "run", "--no-default-features",
     "--features", "nreal rusb", "--example", "read_sensors"],
    cwd=RUST_DIR,
    stdout=subprocess.PIPE,
    stderr=subprocess.DEVNULL,
    text=True,
    bufsize=1,
)

print("IMU akışı başladı. Çıkmak için Ctrl+C\n")

last_print = 0
count = 0

try:
    for line in proc.stdout:
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue

        count += 1
        # ekrana saniyede ~10 kez yaz
        now = time.time()
        if now - last_print > 0.1:
            last_print = now
            ax, ay, az = d["acc"]
            gx, gy, gz = d["gyro"]
            print(f"#{count:5d}  "
                  f"acc=({ax:+6.2f},{ay:+6.2f},{az:+6.2f})  "
                  f"gyro=({gx:+6.2f},{gy:+6.2f},{gz:+6.2f})")
except KeyboardInterrupt:
    proc.terminate()
    print(f"\nDurduruldu, toplam {count} paket alındı.")
