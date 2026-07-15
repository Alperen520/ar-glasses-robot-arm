import subprocess
import json
import os
import time
import numpy as np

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

print("EKSEN TEŞHİSİ — ham ivme (g) ve gyro gösteriliyor. Ctrl+C ile çık.")
print("Sabit dururken yerçekimi ekseni ~±1.00 okunur; o eksen gerçek 'yukarı'dır.")
print("acc = JSON sırasıyla [0,1,2] (REMAP UYGULANMADAN ham).\n")

last = 0.0
try:
    for line in proc.stdout:
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue

        now = time.time()
        if now - last > 0.2:
            last = now
            a = np.array(d["acc"], dtype=np.float64) / 9.81  # g'ye çevir
            g = np.array(d["gyro"], dtype=np.float64)        # rad/s
            print(f"\racc(g)=[{a[0]:+5.2f}, {a[1]:+5.2f}, {a[2]:+5.2f}]  |a|={np.linalg.norm(a):4.2f}"
                  f"   gyro=[{g[0]:+6.2f}, {g[1]:+6.2f}, {g[2]:+6.2f}]   ",
                  end="", flush=True)
except KeyboardInterrupt:
    proc.terminate()
    print("\nDurduruldu.")
