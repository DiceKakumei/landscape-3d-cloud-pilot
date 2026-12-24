"""描いた絵に、レンズのにじみ・周辺減光・粒子を少し足す。 python3 shibuya_post.py out day|night"""
import glob, sys
import numpy as np
from PIL import Image, ImageFilter
for f in glob.glob(f'{sys.argv[1]}/{sys.argv[2]}_*.png'):
    im = Image.open(f).convert('RGB'); W, H = im.size; a = np.asarray(im, np.float32) / 255; n = sys.argv[2] == 'night'
    hi = Image.fromarray((np.clip(a - (.72 if n else .90), 0, 1) * 255).astype(np.uint8)); b = sum(w * np.asarray(hi.filter(ImageFilter.GaussianBlur(W * r)), np.float32) / 255 for r, w in ((.003, .5), (.012, .7), (.04, .8)))
    a = 1 - (1 - a) * (1 - np.clip(b * (1. if n else .35), 0, 1)); y, x = np.mgrid[-1:1:H * 1j, -1:1:W * 1j]; a *= (1 - .14 * (x * x + y * y))[..., None]
    g = np.random.default_rng(1).normal(0, .006 if n else .004, (H, W, 1)); Image.fromarray((np.clip(a + g, 0, 1) * 255).astype(np.uint8)).save(f[:-4] + '.jpg', quality=93)
