---
name: blender-2d-cartoon
description: Draws and animates 2D cartoon characters inside 3D Blender sets, in the style of viral vertical story shorts, with big round heads, very thick black outlines, stick arms and legs, tiny deadpan faces, cinematic 3D lighting and 1 to 3 word captions. Ships a tested Python kit with characters, 24 faces, 24 poses, walking, lip movement, props, sets, camera, rendering and captions, so no reference video or picture is needed. Use this whenever someone wants a 2D, flat, cartoon, cutout, stick-figure or explainer-style character, scene, animation or short made in Blender, says things like "the 2D design", "that cartoon style", "like my 2D video", "draw a guy who...", or asks for a funny or narrated cartoon short, even if they do not say Blender or name this skill. Not for realistic or fully 3D-modelled characters.
compatibility: Blender 5.2 (tested). 4.2 to 5.1 should work but were not tested. Python with av, opencv-python, pillow and numpy for the final MP4; faster-whisper only for voice timing.
---

# 2D cartoon people in a 3D Blender world

The people are flat ink drawings. Everything around them is real 3D with real light. That contrast is the style: simple funny faces in front of a set that looks like an expensive film.

**Look at `assets/cast.jpg`, `assets/faces.jpg` and `assets/poses.jpg` first.** They were made with this kit and show what the result must look like, with the names to use in code. There is no need to ask the user for a reference.

Read when needed:
- `references/style.md`: the rules of the look and of the acting, with numbers. Read it before the first scene.
- `references/kit.md`: every character option, action, prop, set piece and drawing tool.
- `examples/night_watch.py`: a complete 9-second scene to copy from.

## How to work

1. **Words first.** Write the story beats as `(start, end, "words")`. If there is a voice, make it first and get the real times with `scripts/words.py`. Every action is then hung on a word; retiming afterwards is far more work.
2. **Write one scene script** (template below) in the user's project folder, not inside the skill.
3. **Build with stills**: 8 to 12 small pictures at the important moments, joined with `scripts/sheet.py`. Look at them and fix. This takes about half a minute, so do it as often as needed.
4. **Check the movement**: render at `--percent 40 --samples 8`, then look at a sheet of every 4th frame around walks, throws and shocks.
5. **Render full size, finish** with captions and sound, and look at frames taken from the finished MP4.

Show the user the stills early. Changing a character costs seconds before the final render and many minutes after it.

## Scene template

```python
import os, sys
sys.path.insert(0, r"PATH/TO/THIS/SKILL/scripts")
sys.dont_write_bytecode = True
from toon2d import *
import toon_sets as S

st = Stage("scene1", seconds=6)                 # 1080 x 1920, 30 fps
S.camp_night(st)                                # or S.field_day(st), S.room(st), or your own set

ana = st.toon("ana", at=(-.75, 0), skin="brown", hair="afro", outfit="#e2a72e", pattern="stripes", items=["collar"])
leo = st.toon("leo", at=(.75, .3), skin="pale", hair="short", hat="cap", hat_color="#c9332f", outfit="#e9e2d4", items=["overalls"])
bomb = st.prop(S.bomb(st))

ana.pose(0, "hold", face="smug", look=.6);  bomb.hold(0, ana, "R")
leo.pose(0, "hips", face="bored", look=-.6)
ana.say([(.3, .6, "Catch"), (.6, .9, "this.")])
ana.pose(1.0, "push");  bomb.toss(1.1, .45, (leo, "L"));  bomb.hold(1.55, leo, "L", (-.08, .05))
leo.pose(1.25, "reach", mirror=True, face="surprised")
leo.pose(1.7, "hold", face="shocked", look=0);  leo.hop(1.75)
ana.pose(1.9, "laugh", face="laughing")

c = st.cam
c.cut(0, *c.frame((0, 0, 1.15), tall=4.6, yaw=6))
c.glide(0, 1.6, *c.frame((0, 0, 1.15), tall=4.3, yaw=-3))
c.cut(1.7, *c.frame((.75, .3, 1.55), tall=2.3));  c.shake(1.75)

st.bake()                                       # once, after everything is described
st.save("out/scene1.blend")
st.stills("out/stills", [.4, .9, 1.3, 1.6, 1.9, 2.5])
```

```
blender -b --factory-startup --python-exit-code 1 --python scene1.py
python SKILL/scripts/sheet.py out/check.jpg out/stills
python SKILL/scripts/render.py out/scene1.blend out/frames --jobs 2          (continues if it was stopped)
python SKILL/scripts/finish.py out/frames out/scene1.mp4 --captions captions.json --audio voice.wav
```

`render.py` finds Blender in the usual places; otherwise pass `--blender PATH`. More than one scene: one script and one .blend each, then join the numbered frames, or finish each and cut them together. Two to three jobs suit a PC with 16 GB of memory.

**Inside an open Blender window** (Blender connector): send the same script as code. `Stage` makes its own scene and leaves the user's other scenes alone; running it again replaces only the scene it made earlier. After editing the kit, `importlib.reload(toon2d)`. Prefer the headless way for renders, because the window freezes while it works.

## What makes it look right

These are the things that break the style when they are missed:

- **Thick lines.** The outline is about 5 % of the head's width, and arms and legs are as thick as the outline. Thin lines make it look like clip art. Give props that people hold real 3D material instead of an outline.
- **Small faces, big heads.** Eyes, brows and mouth stay small in the middle of a large empty face. Do not enlarge them to show more feeling; change the brows, the head tilt and the signs (sweat, lines, "!").
- **Deadpan first.** `bored`, `smug` and `suspicious` are the normal state. The shock is funny because it interrupts them.
- **Snap, then hold.** A pose arrives in 0.1 to 0.2 s and stays until the next idea. Do not let people float slowly from pose to pose.
- **The head turns by sliding the face** (`look`). People talk to each other with `look` of about ±0.6, and glance at us with 0.
- **The camera never stands still.** Each shot glides slowly and lasts 1.5 to 3.5 s, and the cut lands on a word.
- **Black limbs need a ground that is not black.** At night keep the ground mid-brown and use `S.fill_light`.
- **One warm light against a cool world**, or the other way round. Flat even light looks cheap.
- **Leave the caption zone free**: captions sit 70 % down the picture. Keep faces and important hands above it.

## Check the stills

`bake()` prints notes that start with `[toon2d]` when heads touch each other, are cut by the picture, or sit where the captions go. Entrances and exits are normal; fix the rest. Then look for these before rendering at full size: a head or hand cut by the side of the picture (a tall frame shows only `tall x 9/16` in width); people hiding each other's faces (flat people cut through each other when they stand at the same depth: keep those who come close 0.3 apart in y); feet in the air or in the ground; hands that do not reach the prop; a prop hidden behind a body; limbs lost on a dark floor; the person facing away from whoever they talk to; a face that does not match the sentence.

## New characters and objects

Combine skin, hair, hat, beard, outfit colour, pattern and items first: that already gives thousands of people. Make neighbours different in at least three of these, and give each person one strong colour so they are recognised at once when the camera cuts.

For anything the kit lacks, draw it with the same tools, for example an eyepatch or a chest logo:

```python
with leo.draw_on("face") as d:                  # also "head" and "body"
    d.fill(ellipse(-.11, 0, .075, .07), INK).stroke([(-.40, .16), (.42, .10)], .012)
```

`references/kit.md` explains `fill`, `soft`, `ring` and `stroke`. If a new hair, hat or outfit will be used again, add it to `draw_hair`, `draw_hat` or `draw_outfit` in a copy of the kit in the project.

Design original people. The style is free to use; characters, logos and scenes from someone else's video are not.

## Voice and sound

The kit draws and animates; it makes no sound. A finished film without sound is fine, so do not install a voice tool unasked. When the user gives a voice file (their own recording works well), run `scripts/words.py voice.wav out --script "exact words"`: `words.json` goes to `toon.say(...)` for whoever speaks on screen, `captions.json` goes to `finish.py`, and `finish.py --audio voice.wav` puts the sound in. A narrator needs no lips. `words.py` needs `faster-whisper`; if it is missing, ask before installing it, or write the caption times by hand.
