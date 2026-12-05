# 描画コマを横並びにして mp4 と一覧画像(最大8時点)を作る
import json, os, subprocess, sys
from PIL import Image, ImageDraw
name = sys.argv[1]; m = json.load(open("out/frames/meta.json", encoding="utf-8")); n = len(m["times"]); os.makedirs("comp", exist_ok=True)
def row(i):
    ims = []
    for v in m["views"]:
        f = Image.open("out/frames/%s_%04d.png" % (v, i)).convert("RGBA"); bg = Image.new("RGBA", f.size, (232, 232, 236, 255)); bg.alpha_composite(f); ims.append(bg)
    r = Image.new("RGB", (540 * len(ims), 540))
    for k, im in enumerate(ims): r.paste(im.convert("RGB"), (540 * k, 0))
    ImageDraw.Draw(r).text((8, 8), "%s  %.2fs" % (name, m["times"][i]), fill=(40, 40, 40))
    return r
rows = [row(i) for i in range(n)]
pick = [round((n - 1) * i / 7) for i in range(8)] if n > 8 else list(range(n))
sheet = Image.new("RGB", (1620, 540 * len(pick)))
for k, i in enumerate(pick): sheet.paste(rows[i], (0, 540 * k))
sheet.resize((1080, 360 * len(pick))).save("out/%s_sheet.jpg" % name, quality=85)
if n > 12:
    for i, r in enumerate(rows): r.save("comp/%04d.png" % i)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "15", "-i", "comp/%04d.png", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24", "out/%s.mp4" % name], check=True)
os.makedirs("out/frames_keep", exist_ok=True)
for k in range(4): rows[round((n - 1) * (2 * k + 1) / 8)].crop((540, 0, 1080, 540)).save("out/frames_keep/%d.png" % k)
# カタログ用の小さい一覧(斜めの視点の4時点)。Webカタログの容量上限があるので小さく作る
v = m["views"][1]; t = Image.new("RGB", (800, 200))
for k in range(4):
    f = Image.open("out/frames_keep/%d.png" % k).convert("RGB").resize((200, 200)); t.paste(f, (200 * k, 0))
t.save("out/%s_thumb.jpg" % name, quality=72)
import shutil; shutil.rmtree("out/frames_keep")
