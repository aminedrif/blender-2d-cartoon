"""When is each word really spoken? Listens to a voice file and writes the times for captions and lips. Needs: pip install faster-whisper

    python words.py voice.wav OUT_DIR [--script "The exact words that are said."] [--lang en]

Writes OUT_DIR/words.json [[start, end, "word"], ...] for toon.say() and OUT_DIR/captions.json (1 to 3 words each) for finish.py.
With --script the caption text is yours and only the times are heard; it stops if the number of words does not match.
"""
import argparse
import json
import os
import sys

try:
    from faster_whisper import WhisperModel
except ImportError:
    sys.exit("faster-whisper is missing. Install once with: pip install faster-whisper")

a = argparse.ArgumentParser()
a.add_argument("voice"); a.add_argument("out"); a.add_argument("--script"); a.add_argument("--lang", default="en"); a.add_argument("--model", default="base")
a = a.parse_args()
segs, _ = WhisperModel(a.model, device="cpu", compute_type="int8", cpu_threads=4).transcribe(a.voice, language=a.lang, word_timestamps=True, beam_size=5)
words = [[round(float(w.start), 3), round(float(w.end), 3), w.word.strip()] for s in segs for w in s.words]
if a.script:
    mine = a.script.split()
    if len(mine) != len(words):
        sys.exit(f"heard {len(words)} words, the script has {len(mine)}. Heard: " + " ".join(w[2] for w in words))
    words = [[s, e, m] for (s, e, _), m in zip(words, mine)]

caps, cur = [], []
for i, w in enumerate(words):
    cur.append(w)
    nxt = words[i + 1] if i + 1 < len(words) else None
    text = " ".join(x[2] for x in cur)
    if not nxt or len(cur) == 3 or len(text) + len(nxt[2]) > 13 or w[2][-1] in ".,!?;:" or nxt[0] - w[1] > .25 or w[1] - cur[0][0] > .45:
        end = nxt[0] if nxt and nxt[0] - w[1] < .6 else w[1] + .25         # stay until the next words come
        caps.append([cur[0][0], round(end, 3), text])
        cur = []
os.makedirs(a.out, exist_ok=True)
json.dump(words, open(os.path.join(a.out, "words.json"), "w", encoding="utf-8"), ensure_ascii=False)
json.dump(caps, open(os.path.join(a.out, "captions.json"), "w", encoding="utf-8"), ensure_ascii=False)
print(f"{len(words)} words, {len(caps)} captions:", " | ".join(f"{c[0]:.2f} {c[2]}" for c in caps))
