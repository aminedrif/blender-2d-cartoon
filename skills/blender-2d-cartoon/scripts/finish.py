"""Frames + captions + sound -> MP4, with the soft glow and dark corners of the style. Needs: pip install av opencv-python pillow numpy

    python finish.py FRAMES_DIR OUT.mp4 [--captions captions.json] [--audio sound.wav] [--fps 30] [--glow 1] [--still 45,90 --to DIR]

captions.json = [[start, end, "one to three words"], ...] in seconds.
"""
import argparse
import glob
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction

try:
    import av
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
except ImportError as e:
    sys.exit(f"{e}. Install once with: pip install av opencv-python pillow numpy")

a = argparse.ArgumentParser()
a.add_argument("frames"); a.add_argument("out")
a.add_argument("--captions"); a.add_argument("--audio"); a.add_argument("--font"); a.add_argument("--still"); a.add_argument("--to", default=".")
a.add_argument("--fps", type=int, default=30); a.add_argument("--glow", type=float, default=1.); a.add_argument("--crf", type=int, default=17)
a = a.parse_args()
files = sorted(glob.glob(os.path.join(a.frames, "f*.png")))
files = [f for f in files if not f.endswith(".part.png")] or sys.exit("no frames found")
nums = [int(os.path.basename(f)[1:-4]) for f in files]
if nums != list(range(nums[0], nums[0] + len(nums))):
    sys.exit("some frames are missing, run render.py again")
H, W = cv2.imread(files[0]).shape[:2]
caps = [(float(s), float(e), t) for s, e, t in json.load(open(a.captions, encoding="utf-8"))] if a.captions else []

FONTS = [a.font, "C:/Windows/Fonts/ariblk.ttf", "/System/Library/Fonts/Supplemental/Arial Black.ttf", "C:/Windows/Fonts/arialbd.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
FONT = next((f for f in FONTS if f and os.path.isfile(f)), None)
k = W / 1080
PAD = round(130 * k)


def caption(text):
    """White heavy letters, thick black edge, about 70 % down the screen."""
    size = 78 * k
    font = ImageFont.truetype(FONT, round(size)) if FONT else ImageFont.load_default(round(size))
    while font.getlength(text) > W * .86:
        size *= .94
        font = ImageFont.truetype(FONT, round(size)) if FONT else ImageFont.load_default(round(size))
    im = Image.new("RGBA", (W, PAD * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((W / 2 + 3 * k, PAD + 5 * k), text, font=font, anchor="mm", fill=(0, 0, 0, 150), stroke_width=round(11 * k), stroke_fill=(0, 0, 0, 150))
    d.text((W / 2, PAD), text, font=font, anchor="mm", fill=(255, 255, 255, 255), stroke_width=round(10 * k), stroke_fill=(10, 8, 14, 255))
    return np.asarray(im).astype(np.float32)


pics = {t: caption(t) for *_, t in caps}
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - .28 * np.clip(((xx / W - .5) / .75) ** 2 + ((yy / H - .5) / .72) ** 2, 0, 1) ** 1.4)[..., None]


def picture(i):
    img = cv2.imread(files[i])
    if img is None or img.shape[:2] != (H, W):
        raise SystemExit(f"bad frame {files[i]}")
    img = img[..., ::-1].astype(np.float32)
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    warm = np.clip((small[..., :1] - small[..., 2:]) / 120, .10, 1)                 # fire and lamps glow, white faces do not
    hot = small * np.clip((small.max(axis=2, keepdims=True) - 170) / 85, 0, 1) * warm * a.glow
    glow = cv2.GaussianBlur(hot, (0, 0), 7 * k) * .34 + cv2.GaussianBlur(hot, (0, 0), 28 * k) * .50
    img = 255 - (255 - img) * (255 - np.clip(cv2.resize(glow, (W, H)), 0, 255)) / 255
    img *= VIG
    t = i / a.fps
    for s, e, text in caps:
        if s <= t < e:
            u = min((t - s) / .08, 1)
            z = .90 + .10 * u + .04 * np.sin(np.pi * u)
            c = cv2.warpAffine(pics[text], np.float32([[z, 0, W / 2 * (1 - z)], [0, z, PAD * (1 - z)]]), (W, PAD * 2))
            y = int(H * .705) - PAD
            al = c[..., 3:] / 255
            img[y:y + PAD * 2] = img[y:y + PAD * 2] * (1 - al) + c[..., :3] * al
            break
    return np.clip(img, 0, 255).astype(np.uint8)


if a.still:
    os.makedirs(a.to, exist_ok=True)
    for f in map(int, a.still.split(",")):
        Image.fromarray(picture(f - nums[0])).save(os.path.join(a.to, f"still{f:05d}.png"))
    raise SystemExit

with av.open(a.out, "w", options={"movflags": "+faststart"}) as c:
    v = c.add_stream("libx264", rate=a.fps)
    v.width, v.height, v.pix_fmt, v.time_base, v.options = W // 2 * 2, H // 2 * 2, "yuv420p", Fraction(1, a.fps), {"crf": str(a.crf), "preset": "medium"}
    snd = None
    if a.audio:
        snd = av.open(a.audio)
        out_a = c.add_stream("aac", rate=44100)
        out_a.bit_rate = 192000
    with ThreadPoolExecutor(4) as pool:
        for s in range(0, len(files), 8):
            for i, img in enumerate(pool.map(picture, range(s, min(s + 8, len(files)))), s):
                f = av.VideoFrame.from_ndarray(np.ascontiguousarray(img[:H // 2 * 2, :W // 2 * 2]), format="rgb24")
                f.pts = i
                c.mux(v.encode(f))
    c.mux(v.encode())
    if snd:
        rs, end, pos = av.AudioResampler("fltp", "stereo", 44100), len(files) / a.fps, 0
        for fr in snd.decode(audio=0):
            for g in rs.resample(fr):
                if pos / 44100 < end:
                    g.pts, g.time_base = pos, Fraction(1, 44100)
                    pos += g.samples
                    c.mux(out_a.encode(g))
        c.mux(out_a.encode())
        snd.close()
print("wrote", a.out, f"{len(files) / a.fps:.1f}s {W}x{H}", round(os.path.getsize(a.out) / 1e6, 1), "MB")
