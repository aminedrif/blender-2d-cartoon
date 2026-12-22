# Blender 2D Cartoon: a skill for Claude

Tell Claude a funny idea. It draws the characters, animates them in Blender and gives you a vertical video.

<p align="center"><img src="docs/demo.gif" width="300" alt="A kid steals a gold cup from a sleeping guard, steps on a stick, and both of them panic"></p>

Flat ink characters with big heads and thick lines, inside real 3D sets with film lighting. The style of viral story shorts. You do not need to send a reference video or picture.

## What you need

- [Blender](https://www.blender.org/download/) 5.2 (tested). 4.2 to 5.1 should work, but were not tested.
- Claude Code, or the Claude desktop app (Code tab), on the same computer as Blender.
- Python with four packages, for the final MP4: `pip install av opencv-python pillow numpy`

## Install

Choose one way.

### 1. In the terminal

```
claude plugin marketplace add aminedrif/blender-2d-cartoon
claude plugin install blender-2d-cartoon@aminedrif
```

Then start a new Claude session.

### 2. Let Claude do it

Open Claude Code and paste this:

> Install this skill for me: https://github.com/aminedrif/blender-2d-cartoon

Or download [blender-2d-cartoon.skill](https://github.com/aminedrif/blender-2d-cartoon/raw/main/blender-2d-cartoon.skill) and upload it on the page where you manage your Claude skills.

### 3. Download and unzip

1. On this page, click **Code**, then **Download ZIP**, and unzip it.
2. Open the folder `skills`. Copy the folder `blender-2d-cartoon` that is inside it.
3. Paste it here:
   - Windows: `C:\Users\YOUR NAME\.claude\skills\`
   - Mac and Linux: `~/.claude/skills/`

If the `skills` folder does not exist there, create it. The result must be `.claude/skills/blender-2d-cartoon/SKILL.md`. Then start a new Claude session.

## Install in other AI tools

This skill uses the open [Agent Skills](https://agentskills.io) format, so it is not only for Claude. **Codex (GPT), Gemini CLI, Google Antigravity, Cursor and GitHub Copilot** all read the same folder, `.agents/skills`:

1. On this page, click **Code**, then **Download ZIP**, and unzip it.
2. Open the folder `skills`. Copy the folder `blender-2d-cartoon` that is inside it.
3. Paste it here, and create the folders if they do not exist:
   - Windows: `C:\Users\YOUR NAME\.agents\skills\`
   - Mac and Linux: `~/.agents/skills/`
4. Start a new session.

If your Antigravity CLI does not find it there, use `.gemini/config/skills/` in your user folder.

The tool must be able to run programs on your computer, because it starts Blender. A chat website alone cannot do that. Antigravity was tested and finds the skill. Full videos were made with Claude only, so results with other models can be different.

## Use it

Just ask, in your own words:

- *Make a 2D cartoon of a guy who steals his boss's sandwich.*
- *Draw a grumpy king with a crown and a big beard, then make him fall asleep on his throne.*
- *Make a 20 second funny short in Blender: two friends find a bomb at a campfire.*

Claude shows you small pictures first, so you can change things before the long render.

## What is inside

| | |
|---|---|
| **People** | 6 skin tones or any colour you like, with hair, hats, beards, clothes and patterns to mix |
| **Acting** | 24 faces, 24 poses, walk, run, jump, throw, hold, talk with moving lips |
| **Places** | night camp, sunny field, room, plus pieces to build your own |
| **Film** | moving camera, captions, render that continues if it was stopped |

![Characters](skills/blender-2d-cartoon/assets/cast.jpg)
![Faces](skills/blender-2d-cartoon/assets/faces.jpg)
![Poses](skills/blender-2d-cartoon/assets/poses.jpg)

## Sound

There is no voice in this skill, so it stays small. You can give Claude your own voice recording, and it matches the captions and lips to it (this needs `pip install faster-whisper`).

## Try it without Claude

```
blender -b --factory-startup --python skills/blender-2d-cartoon/examples/night_watch.py -- out 0.7,4.4,7.4
```

This draws three pictures of the demo in `out/stills`.

## License

[MIT](LICENSE): free to use, change and share. Not an official Anthropic or Blender project.
