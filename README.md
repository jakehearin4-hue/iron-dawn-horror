# Iron Dawn Horror — The Night Operator

Daily narrated horror **YouTube Shorts** (vertical 1080x1920, under 3 minutes) set in the Iron Dawn world: the year is the early 2000s, World War 2 never ended, and the front lines are dieselpunk mixed with retro cyberpunk (diesel walkers, cathode screens, brass prosthetics, propaganda radio).

The host is **the Night Operator**, an old soldier broadcasting from a forgotten bunker on a frequency nobody is supposed to hear.

## Layout
- `pipeline/make_episode.py` — turns a story into a narrated vertical Short + thumbnail: real-time 3D scenes (three.js in headless Chromium, `pipeline/render3d/`), word-by-word animated captions, film grain, glitch cuts, drones and booms.
- `pipeline/render3d/scenes.js` — the 3D scene library. `pipeline/art.py`, `art_extra.py` — old 2D art, used only as a fallback.
- Voice: ElevenLabs narration when `narration.mp3` + `words.json` are in the episode folder, otherwise local Kokoro (`am_fenrir`).
- `stories/epNNN.txt` — story scripts. `videos/epNNN.mp4`, `thumbnails/epNNN.jpg` — rendered episodes (raw links are used for YouTube upload).
- `episodes.md` — log of every episode. Read it before writing a new story so ideas never repeat.

## What works on the channel (YouTube stats, Dec 2026)
Viewers swipe away early: average watch time was 15-50 s on 2-minute videos. Best performers ("The Lights Above the Clouds", "The Brass Hand Ward", "The Eleventh Plate") are built on one vivid, uncanny image that escalates. So: **45-60 second Shorts**, no intro — the first sentence IS the hook, one striking image, fast escalation, twist, a final line aimed at the listener.

## Story file format
```
TITLE: <title>
SUBTITLE: Iron Dawn Horror Stories — Episode N
[scene]
Paragraph text...
```
Scenes (3D sets): `bunker radio trench screen walker tunnel sea sky train ruins forest hospital end`.
Target length **110-140 words** (about 45-60 seconds). make_episode.py refuses narration over 70 seconds. 3-5 [scene] sections. Short punchy sentences, numbers as words. ElevenLabs v4 audio tags such as `[whispers]` may be used inline sparingly; they are spoken as direction and hidden from captions. Vary the setting, the kind of horror (ghost, body horror, machine, psychological, folk, cosmic), and the main character's role from episode to episode.

## Setup on a fresh machine
```
pip install --break-system-packages kokoro-onnx soundfile
cd pipeline
curl -sSLO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -sSLO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
(cd render3d && npm install)          # three.js; Playwright + Chromium must already be present
mkdir -p ../work/epNNN && cp ../stories/epNNN.txt ../work/epNNN/story.txt
python3 make_episode.py ../work/epNNN --script   # writes narration.txt (text for ElevenLabs)
# optional: put ElevenLabs narration.mp3 + words.json into ../work/epNNN/
python3 make_episode.py ../work/epNNN            # -> video.mp4 (about 6 minutes), thumbnail.jpg
```
ElevenLabs voice: "Jack - Deep Dark Horror Narrator" (voice_id `BVPhWQykET1TSvfGzrUr`), model `eleven_v4`, one generation per episode. The model files and node_modules are git-ignored.
