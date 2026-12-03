# 本番: 1ジョブ=1視点(入力 frames に視点名)。front のジョブだけ .blend も保存する
import os
V = os.environ["FRAMES"]
STEP = 1; VSEL = (V,); SAVE = V == "front"
exec(compile(open("scripts/parka_off4.py", encoding="utf-8").read(), "parka_off4.py", "exec"))
