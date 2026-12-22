"""Render every frame of a .blend with several Blender processes at once. Stopping and starting again continues where it was.

    python render.py film.blend FRAMES_DIR [--jobs 2] [--percent 100] [--samples 24] [--from 1 --to 240] [--blender PATH] [--redo]
"""
import argparse
import os
import shutil
import subprocess
import sys
import time

WORK = r'''
import bpy, os, sys
blend, out, pct, samples, frames = sys.argv[sys.argv.index("--") + 1:]
sc = next((s for s in bpy.data.scenes if s.get("toon2d")), bpy.context.scene)
sc.render.resolution_percentage = int(pct)
if int(samples): sc.eevee.taa_render_samples = int(samples)
for f in map(int, frames.split(",")):
    path = os.path.join(out, f"f{f:05d}.png")
    if os.path.exists(path): continue
    sc.frame_set(f)
    sc.render.filepath = path + ".part.png"
    bpy.ops.render.render(write_still=True, scene=sc.name)
    os.replace(path + ".part.png", path)
'''


def find_blender():
    seen = [os.environ.get("BLENDER", ""), shutil.which("blender") or "", "D:/blender/blender.exe", "/Applications/Blender.app/Contents/MacOS/Blender", "/usr/bin/blender"]
    for base in ("C:/Program Files/Blender Foundation", "D:/Blender Foundation"):
        if os.path.isdir(base):
            seen += [os.path.join(base, d, "blender.exe") for d in sorted(os.listdir(base), reverse=True)]
    return next((p for p in seen if p and os.path.isfile(p)), None)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("blend"); a.add_argument("out")
    for k, d in (("--jobs", 2), ("--percent", 100), ("--samples", 0), ("--from", 1), ("--to", 0)):
        a.add_argument(k, type=int, default=d)
    a.add_argument("--blender"); a.add_argument("--redo", action="store_true")
    a = a.parse_args()
    exe = a.blender or find_blender() or sys.exit("Blender not found: pass --blender PATH")
    os.makedirs(a.out, exist_ok=True)
    last = a.to
    if not last:
        q = subprocess.run([exe, "-b", a.blend, "--python-expr", "import bpy;s=next((s for s in bpy.data.scenes if s.get('toon2d')),bpy.context.scene);print('LAST',s.frame_end)"], capture_output=True, text=True, errors="replace")
        last = int(next(l for l in q.stdout.splitlines() if l.startswith("LAST")).split()[1])
    todo = [f for f in range(getattr(a, "from"), last + 1)]
    name = lambda f: os.path.join(a.out, f"f{f:05d}.png")
    if a.redo:
        for f in todo:
            if os.path.exists(name(f)):
                os.remove(name(f))
    todo = [f for f in todo if not os.path.exists(name(f))]
    script = os.path.join(a.out, "_render_worker.py")
    open(script, "w").write(WORK)
    t = time.time()
    jobs = [subprocess.Popen([exe, "-b", a.blend, "--python-exit-code", "1", "--python", script, "--", a.blend, os.path.abspath(a.out), str(a.percent), str(a.samples), ",".join(map(str, todo[i::a.jobs]))],
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace") for i in range(a.jobs) if todo[i::a.jobs]]
    errs = [j.communicate()[1] for j in jobs]
    os.remove(script)
    missing = [f for f in todo if not os.path.exists(name(f))]
    print(f"{len(todo) - len(missing)} frames in {time.time() - t:.0f}s, {len(missing)} missing")
    if missing:
        sys.exit("\n".join(e[-1500:] for e in errs if e))
