"""Example scene (9 s): a kid sneaks up to steal the gold while the guard sleeps by the fire.

    blender -b --factory-startup --python-exit-code 1 --python night_watch.py -- OUT_DIR [still seconds, e.g. 0.5,2,4]
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
sys.dont_write_bytecode = True
import toon_sets as S
from toon2d import *

args = sys.argv[sys.argv.index("--") + 1:]
OUT = args[0]

# 1. words first: every action below hangs on these times
WORDS = [(.3, .7, "This guard"), (.7, 1.3, "never sleeps."), (1.9, 2.5, "Almost"), (2.5, 3.0, "never."), (3.4, 3.9, "So the kid"), (3.9, 4.6, "sneaks in"),
         (4.6, 5.3, "for the gold,"), (5.9, 6.3, "and then"), (6.3, 6.9, "a stick"), (6.9, 7.4, "cracks.")]
CRACK = 6.95

# 2. the place
st = Stage("night_watch", seconds=9)
S.camp_night(st, fire=(1.55, .7, 0))
S.table(st, (-.15, .75, 0), (.7, .5, .5))
S.stool(st, (.45, .05, 0), .44)
gold = st.prop(S.turned(st, "gold_cup", [(.09, 0), (.09, .02), (.025, .05), (.025, .11), (.10, .16), (.12, .28), (.105, .28), (.03, .17)],
                        S.rough(st, "gold", "#e0a21c", "#ffd766", 8, .05, rough_=.25, metal=.9)), at=(-.22, .62, .50))

# 3. the people
guard = st.toon("guard", at=(.45, -.02), skin="brown", hair="short", beard="full", hat="helmet", hat_color="#7d8794", outfit="#b5382c", pattern="bands", items=["belt"])
kid = st.toon("kid", at=(-2.6, .15), size=.78, head=1.12, skin="pale", hair="spiky", hair_color="#c7742a", outfit="#3fae92", pattern="pleats", items=["strap"], extras=("blush",))

guard.pose(0, "sit", face="bored", look=.3)
guard.pose(1.45, face="tired", tilt=6, dur=.5, how="smooth")
guard.pose(1.95, face="asleep", tilt=17, lean=5, dur=.6, how="smooth")
t = kid.walk(3.1, (-.80, .15), "sneak")
kid.pose(3.0, "creep", face="suspicious", look=.8)
kid.pose(t, "stand", face="greedy", look=.7)
kid.reach(t + .15, "R", (-.27, .50, .64))
gold.hold(t + .45, kid, "R", (.05, -.06))
kid.pose(t + .55, "carry", R=(.32, .42), face="smug", look=-.4)
guard.pose(CRACK + .12, "shock", face="shocked", look=-.6, crouch=.30, feet=.20)
guard.hop(CRACK + .12, .16)
kid.pose(CRACK + .02, face="scared", look=.7, lean=-6)
kid.sign(CRACK + .02, CRACK + .9, "exclaim")
kid.hop(CRACK + .05, .14)
guard.pose(CRACK + 1.05, "sit", face="angry", look=-.8, lean=-6)
kid.pose(CRACK + 1.0, "shrug", R=(.42, .38), face="nervous", look=.2)
kid.tremble(CRACK + .3, 9, .006)

# 4. the camera: always moving a little, cuts on the words
c = st.cam
c.cut(0, *c.frame((.55, .2, 1.05), tall=5.4, yaw=-10, pitch=7))
c.glide(0, 1.7, *c.frame((.50, 0, 1.10), tall=3.2, yaw=-4), how="out")
c.glide(1.7, 1.4, *c.frame((.47, 0, 1.22), tall=2.4, yaw=2))
c.cut(3.1, *c.frame((-.12, .1, 1.05), tall=4.9, yaw=4))
c.glide(3.1, 3.6, *c.frame((-.06, .1, 1.05), tall=4.7, yaw=-3))
c.cut(CRACK, *c.frame((-.16, .1, 1.14), tall=4.5, yaw=0, pitch=2))
c.shake(CRACK + .12, .05)
c.glide(CRACK + .3, 1.8, *c.frame((-.16, .1, 1.14), tall=4.3, yaw=2, pitch=3))

st.bake()
os.makedirs(OUT, exist_ok=True)
json.dump(WORDS, open(os.path.join(OUT, "captions.json"), "w"))
st.save(os.path.join(OUT, "night_watch.blend"))
if len(args) > 1:
    st.stills(os.path.join(OUT, "stills"), [float(x) for x in args[1].split(",")])
