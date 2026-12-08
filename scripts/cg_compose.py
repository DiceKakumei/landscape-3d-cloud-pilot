"""背景の板(plateNN.png)に人物の透過コマ(gNNNN.png)を重ねて fNNNN.png にする。引数: <時間割JSON> <フォルダ>"""
import sys, os, glob, json
from PIL import Image

tl = json.load(open(sys.argv[1], encoding="utf-8"))
folder = sys.argv[2]
cuts = sorted(tl["cuts"], key=lambda c: c["t"])
plates = {}
for path in sorted(glob.glob(os.path.join(folder, "g*.png"))):
    n = int(os.path.basename(path)[1:-4])
    i = max(i for i, c in enumerate(cuts) if c["t"] <= (n - 1) / tl["fps"])
    if i not in plates:
        plates[i] = Image.open(os.path.join(folder, f"plate{i:02d}.png")).convert("RGBA")
    Image.alpha_composite(plates[i], Image.open(path).convert("RGBA")).convert("RGB").save(os.path.join(folder, f"f{n:04d}.png"))
print("composed", len(glob.glob(os.path.join(folder, "f*.png"))))
