# The look and the acting, in numbers

Measured on a well-made vertical short of this kind. H = width of the head with its outline.

## Drawing

| Part | Rule |
|---|---|
| Whole person | about 2.4 H tall: head 0.4 of the height, body 0.3, legs 0.3. Children: same head, 78 % of the size |
| Outline | 0.05 H, almost black with a little violet (`#1b1420`), never pure black |
| Head | nearly a circle, slightly narrower at the chin, always a bit tilted |
| Eyes | 0.28 of the head radius left and right of the face's middle, on or just under the middle of the head |
| Resting eye | a flat lid line with a half drop hanging from it |
| Brows | thick in the middle, thin at the ends, floating clearly above the eyes. They carry most of the feeling |
| Mouth | a small dark blob at rest. It becomes big only for shouting, laughing and grinning |
| Nose, ears | none |
| Shading | the colour is flat in the middle and turns lilac-pink at the rim away from the light, like an airbrush. One thin light line at the upper right edge |
| Body | a bean, wider at the bottom, 0.55 H wide and 0.75 H tall. Clothes are patterns and bands cut by the body's edge |
| Arms, legs | one black line each, soft bend, small ball hands with a tiny curl, feet a short stroke |

Skin takes any colour; the lines stay the same. On dark skin the rim shade goes darker instead of pink (the kit does this).

## Set and light

- Real materials with noise and bumps: wood, cloth, stone, iron. Nothing in the set is outlined except cartoon signs and dust.
- Night: sky from `#4d6796` at the horizon to `#10173a`, a huge white moon, layers of blue mist, a fire or lantern as the only warm thing.
- Inside: warm wood and cloth, a rug with a strong pattern, a window showing the cold outside.
- Day: use it as a relief after dark scenes, or for the punchline.
- Faces stay readable everywhere because the kit limits how dark or bright drawings can get (`Stage(ambient=.52)`). Lower it to about .35 for horror.

## Acting

| Moment | How |
|---|---|
| New feeling | two frames of closed eyes, then the new face (automatic). A fright comes at once, without the blink |
| Pose change | 0.12 to 0.20 s with a tiny overshoot (`how="snap"`), then hold for 0.5 s or more |
| Slow feelings (sleepy, sad) | 0.5 s or more with `how="smooth"` |
| Shock | same instant: `pose(t, "shock", face="shocked")`, `hop(t)`, camera `shake(t)`, a "!" sign |
| Anticipation | a small move the other way 0.15 s before a throw or jump, for example lean -8 before a push |
| Reaction chain | the second person reacts 0.15 to 0.3 s after the first |
| Walking | 0.26 s per step, legs swing wide, body leans into it. Sneaking 0.42 s with high knees, running 0.165 s |
| Talking | lips change about 10 times a second; brows and head tilt change on the important word |
| Holding still | breathing and a tiny sway are automatic. Add `turn()` glances so nobody looks frozen |
| Background people | give them their own small reactions; they are half of the fun |

## Camera

- 35 mm lens, chest height, slightly from above for places and slightly from below for proud people.
- Start on the thing that raises the question, in the first second.
- Shot lengths 1.5 to 3.5 s. Cut on a word or on an impact. Now and then glide from one subject to the next instead of cutting.
- Push in slowly for thinking and tension, pull back to reveal, whip (0.2 to 0.3 s glide) for a surprise off screen.
- Low camera right behind a rolling or flying object makes a strong moving shot.

## Captions

White, very heavy letters (Arial Black kind), thick black edge, normal sentence case, 1 to 3 words at a time, centred 70 % down. They change with the voice; no full sentences.
