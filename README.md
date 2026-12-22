# Koma Studio — Script to 9:16 Anime Story Video

A local **Script → Storyboard → 9:16 Anime MP4** production studio inspired by vertical cel-shaded anime short films (midnight-blue opening → amber lantern warmth → crimson action clash → blood moon symbolic shot → golden sunrise farewell, hard cuts, **zero burned-in captions by default**).

## Features

- **Script-to-Storyboard Director** — Paste prose, numbered scenes, or `NAME: "dialogue"` scripts. Automatically extracts locked **Character Bible** visual anchors, splits beats, assigns shot framing, Ken Burns camera moves, lighting color-arc mood, weather particles (`snow`, `embers`, `rain`, `petals`, `dust_motes`), SFX cues, and image/video generation prompts.
- **Pluggable Visual Providers**
  - **Demo / Custom Upload** — Drag or upload your own images or MP4 clips per shot (generated in Muse, Veo, Kling, Runway, Sora, Midjourney, etc.).
  - **Local Atmospheric Canvas** — Instant offline zero-API-key stylized 9:16 backdrop generator.
  - **Gemini Imagen / OpenAI Image / Fal.ai** — Add keys in `.env` to generate live AI keyframes straight from the studio UI.
  - **Replicate / Local ComfyUI** — Ready-to-configure slots listed in the Providers modal.
- **Live 9:16 Canvas Preview** — Scrub and play the storyboard with animated camera moves and particle overlays *before* rendering.
- **FFmpeg Video Compositor (`H.264/AAC`, `+faststart`)** — Smooth Ken Burns motion, combat impact shake, flash-crimson/white cuts, animated snow/embers/rain/petals, mood color grading, vignette, optional captions (off by default).
- **Audio Engine** — Procedural cinematic ambience & SFX bed synthesized in Python (`numpy` — midnight wind, lantern drone, combat impact booms, blood-moon heartbeat, golden sunrise chord swell), plus optional **Edge-TTS** voiceover mixing.
- **Prompt Pack Exporter** — Exports locked character anchors + shot-by-shot Image/Video/Negative prompts in Markdown for external AI video tools.

## Quick Start

### 1. Run the Web Studio

**Windows (easiest — double-click):**
Double-click `start_windows.bat` inside `anime-video-studio`. It creates `.venv`, installs dependencies, checks FFmpeg, and opens `http://127.0.0.1:8765`.

**Windows Command Prompt (`cmd`):**
```cmd
cd anime-video-studio
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
winget install Gyan.FFmpeg
uvicorn backend.server:app --host 127.0.0.1 --port 8765
```

**macOS / Linux:**
```bash
cd anime-video-studio
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.server:app --host 0.0.0.0 --port 8765
```
Open `http://127.0.0.1:8765`.

### 2. Render from CLI
Render the built-in 6-shot **Crimson Snow** anime demo:
```bash
source .venv/bin/activate
python cli.py generate --demo
```

Render any custom script:
```bash
python cli.py generate --script examples/crimson_snow.txt --title "My Anime Story" --out outputs/my_story.mp4
```

Optional flags: `--aspect 9:16|16:9|1:1`, `--resolution 720p|1080p`, `--audio cinematic_ambience|voiceover_and_ambience|voiceover_only|silent`, `--captions`, `--use-llm`, `--provider local_atmospheric|gemini_imagen|openai_image|fal`.

## Connecting External AI APIs

Copy `.env.example` to `.env` and fill in any API key you want to use (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `FAL_KEY`, etc.), then restart the server. Zero keys are required for local storyboard generation, atmospheric rendering, procedural audio, custom frame uploads, and MP4 export.
