# Koma Studio — Script to 9:16 Anime Video (v2.1)

A local **Script → Storyboard → Voiced 9:16 Anime MP4** production studio inspired by vertical cel-shaded anime short films (midnight-blue opening → amber lantern warmth → crimson action clash → blood moon omen → golden sunrise farewell, hard cuts, **zero burned-in captions by default**).

## Features

- **Script-to-Storyboard Director** — Paste prose, numbered scenes, or `NAME: "dialogue"` scripts. Automatically extracts locked **Character Bible** visual anchors, casts **distinct neural voices per character**, assigns camera moves, lighting arcs, weather particles (`snow`, `embers`, `rain`, `petals`, `dust_motes`), SFX cues, and image/motion prompts.
- **Multi-Character Spoken Dialogue (Free, Zero API Key)**
  - Distinct `edge-tts` neural voices per character (`Andrew`, `Ryan`, `Ava`, `Aria`, `Eric`, `Christopher`, `Sonia`, `Guy`).
  - Inline **`Listen`** buttons to audition any character's voice or shot dialogue before rendering.
  - **Smart audio ducking** lowers ambience/music under speech and **auto-fit duration** extends shots so lines never cut mid-sentence.
- **Layered Anime SFX Synthesizer**
  - Procedural stereo sound design in Python/NumPy: `footsteps_snow`, `sword_clash` (metallic katana ring + sparks + sub-bass boom), `fire_burst`, `crow_caw` (raven double-caw + heartbeat), `thunder_rain`, `cabin_warm`, `ominous_pulse`, `gentle_chime`, and `sunrise_swell`.
- **Real Character Motion via Image-to-Video (I2V)**
  - Built-in **`Animate`** (per shot) and **`Animate All (I2V)`** buttons connected to:
    - **Google Veo 3** (`GEMINI_API_KEY` — character motion + native dialogue/sound)
    - **Fal.ai Kling / Wan I2V** (`FAL_KEY`)
    - **Replicate Wan / Kling I2V** (`REPLICATE_API_TOKEN`)
  - Preserves and mixes native audio tracks from animated `.mp4` clips (API-generated or manually uploaded from Muse/Kling/Runway).
- **Cinematic FFmpeg Compositor (`H.264/AAC`, `+faststart`)**
  - Smooth Ken Burns motion, combat impact shake, **action speed-lines**, **blood-moon pulse glow**, **golden-dawn flare bloom**, flash-crimson/white cuts, animated weather particles, and optional captions (default OFF).
- **Prompt Pack Exporter** — Copies locked character anchors + shot-by-shot Image/Video/Negative prompts for external tools.

## Quick Start

### Windows (easiest)
```cmd
git clone https://github.com/bhajhonny/anime-video-studio.git
anime-video-studio\start_windows.bat
```
To update an existing copy:
```cmd
cd /d C:\Users\hp\anime-video-studio
git pull
start_windows.bat
```

### macOS / Linux
```bash
cd anime-video-studio
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.server:app --host 127.0.0.1 --port 8765
```
Open `http://127.0.0.1:8765`.

### CLI Usage
Render the built-in 6-shot **Crimson Snow** demo (voiced dialogue + SFX):
```bash
python cli.py generate --demo
```

Render a custom script (and optionally animate characters via I2V):
```bash
python cli.py generate --script examples/crimson_snow.txt --title "My Story" --out outputs/my_story.mp4
python cli.py generate --script examples/crimson_snow.txt --animate --video-provider fal_video --out outputs/animated.mp4
```

Flags: `--aspect 9:16|16:9|1:1`, `--resolution 720p|1080p`, `--audio voiceover_and_ambience|cinematic_ambience|voiceover_only|silent`, `--provider demo_or_upload|local_atmospheric|gemini_imagen|openai_image|fal`, `--animate`, `--video-provider gemini_veo|fal_video|replicate_video`, `--captions`, `--use-llm`.

## Connecting AI API Keys for Character Motion & Keyframes

Copy `.env.example` to `.env` and fill in any key you want to use:
- `GEMINI_API_KEY` — LLM storyboard director + Imagen 3 keyframes + **Veo 3** character animation & native audio
- `FAL_KEY` — Flux keyframes + **Kling / Wan** Image-to-Video character animation
- `REPLICATE_API_TOKEN` — **Wan / Kling / Hailuo** Image-to-Video character animation
- `OPENAI_API_KEY` — LLM storyboard director + `gpt-image-1` keyframes

Zero API keys are required for local storyboards, multi-character `edge-tts` voices, voice previews, anime SFX, particle/camera motion, custom frame/clip uploads, and FFmpeg MP4 rendering.
