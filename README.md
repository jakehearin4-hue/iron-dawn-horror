# Iron Dawn Horror — The Night Operator

Daily narrated horror stories set in the Iron Dawn world: the year is the early 2000s, World War 2 never ended, and the front lines are dieselpunk mixed with retro cyberpunk (diesel walkers, cathode screens, brass prosthetics, propaganda radio).

The host is **the Night Operator**, an old soldier broadcasting from a forgotten bunker on a frequency nobody is supposed to hear.

## Layout
- `pipeline/make_episode.py` — turns a story file into a narrated video + thumbnail (Kokoro TTS voice `am_fenrir`, ffmpeg).
- `pipeline/voicefx.py` — dramatic pacing rules.
- `stories/epNNN.txt` — story scripts.
- `videos/epNNN.mp4`, `thumbnails/epNNN.jpg` — rendered episodes (public raw links are used for YouTube upload).
- `episodes.md` — log of every episode. Read it before writing a new story so ideas never repeat.

## Story file format
```
TITLE: <title>
SUBTITLE: Iron Dawn Horror Stories — Episode N
[scene]
Paragraph text...
```
Scenes (pick the art for each section): `bunker radio trench screen walker tunnel end`.
Target length 550–700 words (about 4–5 minutes). First person or close third, one strong twist at the end, final line should be a chilling hook aimed at the listener. Vary the setting, the kind of horror (ghost, body horror, machine, psychological, folk, cosmic), and the main character's role from episode to episode.

## Setup on a fresh machine
```
pip install --break-system-packages kokoro-onnx soundfile
cd pipeline
curl -sSLO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -sSLO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
mkdir -p ../work/epNNN && cp ../stories/epNNN.txt ../work/epNNN/story.txt
python3 make_episode.py ../work/epNNN        # -> video.mp4, thumbnail.jpg
```
The model files are git-ignored.
