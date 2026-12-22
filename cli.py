#!/usr/bin/env python3
"""CLI for Koma Studio — convert any script into a 9:16 anime story video."""
from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from dotenv import load_dotenv

from backend.demo_project import build_demo_project
from backend.models import RenderSettings
from backend.providers import animate_shot_to_video, generate_shot_asset
from backend.storage import OUTPUTS_DIR, UPLOADS_DIR, save_project
from backend.storyboard import parse_script_local, parse_script_with_llm
from backend.video_renderer import render_project_video

load_dotenv(Path(__file__).resolve().parent / ".env")


async def _run(args: argparse.Namespace) -> None:
    if args.demo:
        project = build_demo_project()
        print(f"Loaded demo project: {project.title} ({len(project.shots)} shots)")
    else:
        script_path = Path(args.script)
        if not script_path.exists():
            raise SystemExit(f"Script file not found: {script_path}")
        script_text = script_path.read_text(encoding="utf-8")
        title = args.title or script_path.stem.replace("_", " ").title()
        if args.use_llm:
            project = await parse_script_with_llm(title, script_text, style_preset=args.style)
        else:
            project = parse_script_local(title, script_text, style_preset=args.style)
        print(f"Storyboard generated: {project.title} ({len(project.shots)} shots)")

        for shot in project.shots:
            asset_path, kind = await generate_shot_asset(project, shot, args.provider, UPLOADS_DIR)
            shot.asset_path = str(asset_path)
            shot.asset_url = f"/uploads/{asset_path.name}"
            shot.asset_kind = kind  # type: ignore[assignment]
            print(f"  Frame [{shot.id}] -> {asset_path.name} ({kind})")

    settings = RenderSettings(
        aspect_ratio=args.aspect,
        resolution=args.resolution,
        fps=args.fps,
        audio_mode=args.audio,
        captions_enabled=args.captions,
        style_preset=project.style_preset,
        visual_provider=args.provider,
        video_provider=args.video_provider,
    )
    project.settings = settings

    if args.animate:
        print(f"Animating shots with I2V provider: {args.video_provider}...")
        for shot in project.shots:
            vid_path, msg = await animate_shot_to_video(project, shot, args.video_provider, UPLOADS_DIR)
            if vid_path and vid_path.exists():
                shot.asset_path = str(vid_path)
                shot.asset_url = f"/uploads/{vid_path.name}"
                shot.asset_kind = "video"
                print(f"  Animated [{shot.id}] -> {vid_path.name}")
            else:
                print(f"  Skipped [{shot.id}]: {msg}")

    def _cb(pct: float, msg: str) -> None:
        print(f"[{int(pct * 100):3d}%] {msg}")

    mp4_path, duration = await render_project_video(project, settings, OUTPUTS_DIR, progress_cb=_cb)
    if args.out:
        out_dest = Path(args.out)
        out_dest.parent.mkdir(parents=True, exist_ok=True)
        out_dest.write_bytes(mp4_path.read_bytes())
        final_path = out_dest
    else:
        final_path = mp4_path

    project.last_render_path = str(mp4_path)
    project.last_render_url = f"/outputs/{mp4_path.name}"
    project.last_render_duration = duration
    save_project(project)
    print(f"Done! Rendered {duration:.1f}s MP4 -> {final_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Koma Studio — Script to 9:16 Anime Video CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Parse a script and render a vertical anime MP4")
    gen.add_argument("--demo", action="store_true", help="Render the built-in Crimson Snow 6-shot anime demo")
    gen.add_argument("--script", type=str, help="Path to a .txt script file")
    gen.add_argument("--title", type=str, default=None, help="Story title")
    gen.add_argument("--style", type=str, default="winter_cel_anime", help="Style preset id")
    gen.add_argument("--aspect", type=str, default="9:16", choices=["9:16", "16:9", "1:1"])
    gen.add_argument("--resolution", type=str, default="720p", choices=["720p", "1080p"])
    gen.add_argument("--fps", type=int, default=24)
    gen.add_argument(
        "--audio",
        type=str,
        default="voiceover_and_ambience",
        choices=["cinematic_ambience", "voiceover_and_ambience", "voiceover_only", "silent"],
    )
    gen.add_argument(
        "--provider",
        type=str,
        default="local_atmospheric",
        choices=["demo_or_upload", "local_atmospheric", "gemini_imagen", "openai_image", "fal"],
    )
    gen.add_argument("--animate", action="store_true", help="Animate keyframes into moving character clips via I2V API")
    gen.add_argument(
        "--video-provider",
        type=str,
        default="fal_video",
        choices=["gemini_veo", "fal_video", "replicate_video"],
    )
    gen.add_argument("--captions", action="store_true", help="Burn captions into video (off by default)")
    gen.add_argument("--use-llm", action="store_true", help="Use Gemini/OpenAI LLM director if key is set")
    gen.add_argument("--out", type=str, default=None, help="Optional extra output MP4 path")

    args = parser.parse_args()
    if not args.demo and not args.script:
        parser.error("Provide either --demo or --script <path>")
    asyncio.run(_run(args))


if __name__ == "__main__":
    main()
