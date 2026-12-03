import os
V = os.environ["FRAMES"]
STEP = 1; VSEL = (V,); SAVE = V == "front"
exec(compile(open("scripts/parka_off5.py", encoding="utf-8").read(), "parka_off5.py", "exec"))
