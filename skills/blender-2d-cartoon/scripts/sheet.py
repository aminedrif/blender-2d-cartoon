"""One picture with many frames side by side, to check a scene at a glance: python sheet.py OUT.jpg [--cols 5] [--width 300] pictures or folders ..."""
import argparse
import glob
import os

from PIL import Image, ImageDraw

a = argparse.ArgumentParser()
a.add_argument("out"); a.add_argument("src", nargs="+"); a.add_argument("--cols", type=int, default=5); a.add_argument("--width", type=int, default=300); a.add_argument("--every", type=int, default=1)
a = a.parse_args()
files = [f for s in a.src for f in (sorted(glob.glob(os.path.join(s, "*.png"))) if os.path.isdir(s) else [s])][::a.every]
ims = []
for f in files:
    im = Image.open(f).convert("RGB")
    im = im.resize((a.width, round(im.height * a.width / im.width)), Image.LANCZOS)
    ImageDraw.Draw(im).text((6, 5), os.path.basename(f)[:-4], fill="yellow", stroke_width=2, stroke_fill="black")
    ims.append(im)
h = max(i.height for i in ims)
page = Image.new("RGB", (a.width * min(a.cols, len(ims)), h * -(-len(ims) // a.cols)))
for i, im in enumerate(ims):
    page.paste(im, (i % a.cols * a.width, i // a.cols * h))
page.save(a.out, quality=90)
print("wrote", a.out, len(ims), "pictures")
