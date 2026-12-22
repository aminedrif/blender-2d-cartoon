# The kit

Contents: Stage, Characters, Acting, Faces and signs, Poses, Props, Camera, Sets, Drawing tools, Errors

Units: a person is 2.15 tall and stands on z = 0. x = screen right, y = away from us, z = up. Seconds and degrees. Positive lean and tilt go to screen right. "Left" and "right" (L, R) are the sides of the screen.

## Stage

`Stage(name, seconds=6, fps=30, size=(1080, 1920), ambient=.52, tint="#ffffff", samples=24)`
- `ambient`: how bright drawings are without light (0.35 gloomy, 0.52 normal, 0.65 cheerful). `tint` colours that part, for example `"#cdd6ff"` at night.
- `.toon(name, ...)`, `.prop(object, at=)`, `.cam`, `.bake()`, `.save(path)`, `.stills(folder, times, percent=35)`, `.glow_mat(name, colour, strength)`

`bake()` also checks the framing and prints notes (`[toon2d] ...`). After it everything is ordinary keyframes, so the user can also change things by hand in Blender.

## Characters

`st.toon(name, at=(x, y), size=1, skin=, hair=, hair_color=, hat=, hat_color=, beard=, brows=1, outfit=, pattern=, items=[], head=1, body=(1, 1), extras=())`

| Option | Values |
|---|---|
| skin | white, pale, tan, olive, brown, deep, or any `"#rrggbb"` |
| hair | none, short, cap, side, zigzag, afro, spiky, bun, topknot, long, ponytail, mohawk, balding |
| hat | beanie, cap, brim, tophat, cone, crown, headband, helmet, chef |
| beard | goatee, moustache, full |
| outfit | body colour, `"#rrggbb"` |
| pattern | plain, pleats, stripes, bands (armour with studs), dots, plaid |
| items | collar, robe, suit, belt, sash, strap, buttons, zip, pocket, apron, overalls, scarf. With a colour: `("sash", "#8d1f2b")` |
| extras | signs that always show, for example `("blush",)` or `("bags",)` |

Child: `size=.78, head=1.12`. Big person: `size=1.1, body=(1.2, 1.1)`. Thin person: `body=(.85, 1.05)`.

## Acting

| Call | Does |
|---|---|
| `pose(t, name, face=, look=, dur=.2, mirror=False, how="snap", lean=, tilt=, crouch=, L=, R=, feet=)` | body pose; every value can be changed on its own, with or without a pose name |
| `feel(t, face)` | only the face |
| `turn(t, look)` | head: -1 screen left, 0 to us, 1 screen right |
| `walk(t, to=(x, y), style="walk")` | walk, run or sneak; returns the arrival time. Walks to the side, towards us and away |
| `say([(start, end, "word"), ...])` | lips |
| `reach(t, "R", (x, y, z))` | hand to a point in the world, stays there until the next pose |
| `hop(t, height=.22)` | jump of fright or joy |
| `tremble(t0, t1)` | shaking |
| `show_back(t0, t1)` | seen from behind |
| `sign(t0, t1, kind)` | comic sign |
| `blinks = False`, `idle = 0` | switch off blinking or swaying (statues, dead people) |

`how`: snap (default), smooth, linear, in, out. Hands `L=(x, z)`, `R=(x, z)` are measured from the hip: shoulders are at (±.19, .42), the chin at about (0, .5), the eyes at (0, .9). An arm is .60 long and may stretch to .78.

Two walks in a row: `t = a.walk(0, (1, 0)); a.pose(t, "hips"); a.walk(t + 1, (2, 0))`. A walk keeps the arms of the last pose, so `creep` then `walk(..., "sneak")`, or `hold` then `walk` for carrying.

Sitting: pose `sit` puts the hip at .46, right for `S.stool(st, at)`. For other heights `crouch = .76 - seat height`, with feet=.20. Keep the same crouch in every pose while the person sits.

## Faces and signs

Faces: neutral, bored, tired, smug, suspicious, angry, furious, evil, curious, surprised, shocked, scared, nervous, strain, hurt, sad, crying, happy, laughing, excited, greedy, asleep, dead, dizzy.

A new mix: `FACES["proud"] = ("closed", "smirk", .08, -4, .1, ("blush",))` = eyes, mouth, brow height, brow angle (+ angry, - sad), extra lift of the right brow, signs.
- Eyes: lid, angry, sad, side, dot, open, star, wide, squeeze, happy, closed, dead, dizzy
- Mouths: small, flat, smile, smirk, frown, worried, wavy, o, scream, talk, talk_wide, talk_e, laugh, grin, teeth
- Signs: sweat, lines, blush, tears, anger, bags, exclaim, question

## Poses

stand, hips, one_hip, crossed, hold, carry, point, point_up, wave, cheer, shock, scared, shrug, think, facepalm, reach, push, pick_up, creep, sit, back_off, laugh, sad, salute.

One-sided poses act to screen right; `mirror=True` for the left. A new one: `POSES["bow"] = dict(L=(.1, -.1), R=(.2, -.1), lean=35, tilt=10)`.

## Props

`p = st.prop(obj, at=(x, y, z))`, then
- `p.hold(t, toon, "R", off=(right, up))` sticks to the hand from t on
- `p.toss(t, dur, to, height=.5)` flies to a point or to `(toon, "L")`; follow with `hold` or `place` at t + dur
- `p.place(t, at, dur)` moves or puts down; `p.roll(t, dur, to, radius)` rolls

The object's origin is what sticks to the hand. Turned shapes start at their bottom, balls at their middle.

Picking up: `reach` the prop's place, start `hold` when the hand arrives (0.2 s later), then a new pose. Reach a point 0.1 to 0.2 nearer to us than the prop when it lies on a table.

## Camera

`c = st.cam`; `c.frame(look_at, tall, yaw=0, pitch=5)` gives a camera spot showing `tall` units of height; the width is tall x 9/16.

| Shot | tall |
|---|---|
| face | 1.4 |
| waist up | 2.0 |
| whole person | 3.2 |
| two people, 1.2 to 1.5 apart | 4.0 to 4.6 |
| place | 6 or more |

`c.cut(t, *c.frame(...))`, `c.glide(t, dur, *c.frame(...), how="smooth")`, `c.shake(t, amount=.06)`. Look at z of about 1.1 for whole people; 1.6 for faces. A gentle hand-held drift is built in (`c.drift`).

## Sets (`import toon_sets as S`)

Ready: `camp_night(st, fire=(x, y, 0))`, `field_day(st)`, `room(st, w, d, h, wall=, floor=, rug=, window=, power=, night=)`.

Parts, all with `st` first:
- Sky and land: `sky(kind)` night, dusk, day, storm; `moon`, `ground(c1, c2)`, `grass`, `hills`, `trees(kind="pine" or "round")`, `haze(y, h, alpha, colour)`
- Light: `lamp(name, at, power, colour)`, `sun(power, colour, direction)`, `fill_light(power)`, `flicker(light)`
- Things: `campfire(at)`, `lantern(at)`, `tent(at)`, `signpost(at, ["LINE", "LINE"])`, `table(at, size)`, `stool(at, h)`, `crate(at)`, `barrel(at)`, `pot(at)`, `bomb()`
- Effects: `sparks(at, t0=, t1=)`, `poof(t, at)` dust cloud
- Shapes: `box(name, size, at, mat)` standing on `at`, `rod(name, a, b, r, mat)`, `ball(name, r, mat, at)`, `turned(name, [(radius, height), ...], mat, at)` for anything round, `solid(name, verts, faces, mat, at)`, `text3d(name, text, at, size, mat)`
- `rough(name, colour1, colour2, scale, bump, stretch, rough_, metal)` makes the painted 3D materials. The name is the key: the same name gives the same material back

People stand between y = -0.5 and 1. Keep that area free, put furniture at y = 0.6 to 1.5 behind them, and something large and soft at the back.

## Drawing tools

`d = Drawing()`; each shape lies on top of the one before.
- `d.fill(points, colour, line=.04, inside=shape)`: filled shape, with outline, cut to stay inside a round shape
- `d.soft(points, colour, shade)`: round shape with airbrushed rim
- `d.ring(points)`: thick outline on top
- `d.stroke(points, radius, colour, taper=0..1)`: pen line
- `d.build(st, name, parent, y)`: makes the object (y: smaller is nearer to us); not needed with `draw_on`

Point makers: `ellipse(cx, cz, rx, rz, a0=, a1=, p=2, turn=0)` (p of 3 to 4 = rounded box), `smooth(points, closed=False)`, `move(points, dx, dz, scale)`. Colours: `mix(a, b, k)`, `dark(c)`, `light(c)`. Head radius `R` = .40.

`toon.draw_on("head")` has 0,0 in the middle of the head, `"face"` between the eyes (and turns with the face), `"body"` at the hip.

Flat drawn things that are not people (flames, clouds, signs): build a Drawing on an empty with a LOCKED_TRACK constraint to `st.cam.obj`, as `poof` in `toon_sets.py` does.

## Errors

- `unknown face/hair/hat...`: the name is not in the lists above.
- Everything grey or washed out: the view transform was changed; it must stay `Standard`.
- Drawings missing in Cycles: the drawn material needs EEVEE.
- An action before its walk has ended: poses may overlap a walk, but start the next `walk` only after the returned time.
- `bake()` twice doubles the keys: build the Stage again instead.
