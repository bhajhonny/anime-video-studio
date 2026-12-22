from __future__ import annotations

import math
import random
import subprocess
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from .audio_engine import build_project_audio
from .models import RenderSettings, SceneShot, StoryboardProject
from .providers import render_local_atmospheric_frame, target_dimensions


class ParticleSystem:
    def __init__(self, kind: str, w: int, h: int, seed: int) -> None:
        self.kind = kind
        self.w = w
        self.h = h
        rng = random.Random(seed)
        count_map = {
            "snow": 68,
            "embers": 54,
            "rain": 90,
            "petals": 34,
            "dust_motes": 28,
            "none": 0,
        }
        n = count_map.get(kind, 0)
        self.particles: List[Dict[str, float]] = []
        for _ in range(n):
            if kind == "snow":
                self.particles.append({
                    "x": rng.uniform(0, w),
                    "y": rng.uniform(0, h),
                    "r": rng.uniform(1.6, max(4.2, w / 160)),
                    "vx": rng.uniform(-18, 28),
                    "vy": rng.uniform(42, 118),
                    "alpha": rng.uniform(0.35, 0.90),
                    "phase": rng.uniform(0, math.tau),
                })
            elif kind == "embers":
                self.particles.append({
                    "x": rng.uniform(0, w),
                    "y": rng.uniform(0, h),
                    "r": rng.uniform(1.8, max(4.8, w / 145)),
                    "vx": rng.uniform(-35, 45),
                    "vy": rng.uniform(-165, -55),
                    "alpha": rng.uniform(0.45, 1.0),
                    "phase": rng.uniform(0, math.tau),
                })
            elif kind == "rain":
                self.particles.append({
                    "x": rng.uniform(-w * 0.2, w * 1.2),
                    "y": rng.uniform(0, h),
                    "r": rng.uniform(18, 42),
                    "vx": -180.0,
                    "vy": rng.uniform(760, 1150),
                    "alpha": rng.uniform(0.22, 0.55),
                    "phase": 0.0,
                })
            elif kind == "petals":
                self.particles.append({
                    "x": rng.uniform(0, w),
                    "y": rng.uniform(0, h),
                    "r": rng.uniform(4.5, max(9.0, w / 80)),
                    "vx": rng.uniform(22, 62),
                    "vy": rng.uniform(30, 68),
                    "alpha": rng.uniform(0.55, 0.90),
                    "phase": rng.uniform(0, math.tau),
                })
            else:
                self.particles.append({
                    "x": rng.uniform(0, w),
                    "y": rng.uniform(0, h),
                    "r": rng.uniform(1.5, 3.8),
                    "vx": rng.uniform(-12, 16),
                    "vy": rng.uniform(-22, -6),
                    "alpha": rng.uniform(0.20, 0.55),
                    "phase": rng.uniform(0, math.tau),
                })

    def draw_onto(self, frame_rgba: Image.Image, t: float) -> Image.Image:
        if not self.particles:
            return frame_rgba
        overlay = Image.new("RGBA", frame_rgba.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        w, h = self.w, self.h

        for p in self.particles:
            sway = math.sin(t * 1.8 + p["phase"]) * (24.0 if self.kind in ("snow", "petals") else 10.0)
            x = (p["x"] + p["vx"] * t + sway) % w
            y = (p["y"] + p["vy"] * t) % h
            r = p["r"]
            a = int(p["alpha"] * 255)
            if self.kind == "snow":
                d.ellipse([x - r, y - r, x + r, y + r], fill=(240, 248, 255, a))
            elif self.kind == "embers":
                flicker = 0.72 + 0.28 * math.sin(t * 12.0 + p["phase"])
                ea = min(255, int(a * flicker))
                d.ellipse([x - r * 1.6, y - r * 1.6, x + r * 1.6, y + r * 1.6], fill=(255, 92, 24, ea // 3))
                d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 206, 98, ea))
            elif self.kind == "rain":
                d.line([(x, y), (x - r * 0.28, y + r)], fill=(205, 228, 255, a), width=2)
            elif self.kind == "petals":
                wob = math.cos(t * 2.6 + p["phase"]) * r * 0.5
                d.ellipse([x - r, y - r * 0.55 + wob * 0.15, x + r, y + r * 0.55], fill=(255, 198, 212, a))
            else:
                d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 244, 204, a))

        return Image.alpha_composite(frame_rgba, overlay)


def _cover_resize(img: Image.Image, target_w: int, target_h: int, overscan: float = 1.14) -> Image.Image:
    """Resizes image with aspect-fill (zero black bars) and slight overscan for smooth Ken Burns motion."""
    dst_w = int(target_w * overscan)
    dst_h = int(target_h * overscan)
    src_w, src_h = img.size
    scale = max(dst_w / max(1, src_w), dst_h / max(1, src_h))
    new_w = max(dst_w, int(round(src_w * scale)))
    new_h = max(dst_h, int(round(src_h * scale)))
    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - dst_w) // 2
    top = (new_h - dst_h) // 2
    return resized.crop((left, top, left + dst_w, top + dst_h))


def _camera_crop(
    overscan_img: Image.Image,
    target_w: int,
    target_h: int,
    progress: float,
    camera_move: str,
    t: float,
) -> Image.Image:
    ow, oh = overscan_img.size
    # Smooth ease-in-out
    e = 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, progress)))
    max_dx = ow - target_w
    max_dy = oh - target_h

    zoom = 1.0
    off_x = max_dx * 0.5
    off_y = max_dy * 0.5

    if camera_move == "slow_zoom_in":
        zoom = 1.0 + 0.08 * e
    elif camera_move == "slow_zoom_out":
        zoom = 1.08 - 0.08 * e
    elif camera_move == "pan_left":
        off_x = max_dx * (0.9 - 0.8 * e)
    elif camera_move == "pan_right":
        off_x = max_dx * (0.1 + 0.8 * e)
    elif camera_move == "tilt_up":
        off_y = max_dy * (0.92 - 0.84 * e)
    elif camera_move == "tilt_down":
        off_y = max_dy * (0.08 + 0.84 * e)
    elif camera_move == "impact_shake":
        zoom = 1.05 + 0.04 * math.sin(progress * math.pi)
        amp = max(3.0, target_w * 0.012) * math.exp(-abs(progress - 0.42) * 3.0)
        off_x += math.sin(t * 53.0) * amp
        off_y += math.cos(t * 47.0) * amp * 0.8
    else:
        zoom = 1.0 + 0.018 * math.sin(progress * math.pi)

    cw = int(target_w / zoom)
    ch = int(target_h / zoom)
    cx = off_x + (target_w - cw) * 0.5
    cy = off_y + (target_h - ch) * 0.5
    cx = max(0, min(ow - cw, cx))
    cy = max(0, min(oh - ch, cy))
    cropped = overscan_img.crop((int(cx), int(cy), int(cx + cw), int(cy + ch)))
    if cropped.size != (target_w, target_h):
        return cropped.resize((target_w, target_h), Image.Resampling.BILINEAR)
    return cropped


def _apply_grade_and_vignette(
    frame_rgb: Image.Image,
    mood: str,
    vignette_mask: np.ndarray,
) -> Image.Image:
    # Subtle anime contrast polish
    arr = np.asarray(frame_rgb, dtype=np.float32)
    if mood == "golden_dawn":
        arr[:, :, 0] *= 1.05
        arr[:, :, 1] *= 1.02
        arr[:, :, 2] *= 0.96
    elif mood == "crimson_clash":
        arr[:, :, 0] *= 1.08
        arr[:, :, 2] *= 0.94
    elif mood == "midnight_blue":
        arr[:, :, 2] *= 1.05
    arr *= vignette_mask[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def _build_vignette(w: int, h: int, strength: float = 0.24) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / (w * 0.5)
    ny = (yy - h * 0.5) / (h * 0.5)
    dist = np.clip((nx * nx + ny * ny) * 0.65, 0.0, 1.0)
    return 1.0 - dist * strength


def _draw_caption(frame_rgba: Image.Image, text: str) -> Image.Image:
    if not text.strip():
        return frame_rgba
    w, h = frame_rgba.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    font_size = max(22, w // 24)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size)
    except Exception:
        font = ImageFont.load_default()

    # Wrap caption to ~28 chars per line for vertical readability
    words = text.split()
    lines: List[str] = []
    cur = ""
    for word in words:
        cand = f"{cur} {word}".strip()
        if len(cand) <= 28:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    lines = lines[:3]

    line_h = int(font_size * 1.28)
    total_h = len(lines) * line_h
    y_start = int(h * 0.78) - total_h // 2

    for i, line in enumerate(lines):
        bbox = d.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        tx = (w - tw) // 2
        ty = y_start + i * line_h
        # Soft dark drop shadow for legibility
        d.text((tx + 2, ty + 2), line, font=font, fill=(0, 0, 0, 210))
        d.text((tx, ty), line, font=font, fill=(255, 252, 242, 245))
    return Image.alpha_composite(frame_rgba, overlay)


def _resolve_shot_image(
    shot: SceneShot,
    w: int,
    h: int,
    work_dir: Path,
    settings: RenderSettings,
) -> Tuple[Optional[Image.Image], Optional[Path]]:
    if shot.asset_path:
        p = Path(shot.asset_path)
        if p.exists():
            ext = p.suffix.lower()
            if ext in (".mp4", ".mov", ".webm", ".mkv"):
                return None, p
            return Image.open(p).convert("RGB"), None

    # Fallback: synthesize local atmospheric anime frame so rendering always succeeds
    synth = work_dir / f"{shot.id}_synth.jpg"
    render_local_atmospheric_frame(shot, synth, aspect=settings.aspect_ratio, resolution=settings.resolution)
    return Image.open(synth).convert("RGB"), None


def _render_video_clip_segment(
    src_video: Path,
    out_mp4: Path,
    duration_sec: float,
    w: int,
    h: int,
    fps: int,
) -> None:
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=yuv420p"
    subprocess.run(
        [
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(src_video),
            "-t", f"{duration_sec:.3f}",
            "-vf", vf,
            "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _apply_anime_fx(frame_rgba: Image.Image, shot: SceneShot, progress: float, t: float) -> Image.Image:
    """Adds subtle cinematic anime polish without obscuring character art."""
    w, h = frame_rgba.size
    if shot.shot_type == "action_clash":
        # Subtle radial edge speed-lines peaking around clash moment
        intensity = max(0.0, 1.0 - abs(progress - 0.42) * 2.2)
        if intensity > 0.08:
            overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(overlay)
            cx, cy = w * 0.5, h * 0.46
            outer_r = math.hypot(w, h) * 0.58
            inner_r = min(w, h) * 0.34
            rng = random.Random(int(t * 18) + 7)
            for i in range(28):
                ang = (i / 28.0) * math.tau + rng.uniform(-0.07, 0.07)
                r0 = inner_r * rng.uniform(0.92, 1.25)
                x0 = cx + math.cos(ang) * r0
                y0 = cy + math.sin(ang) * r0
                x1 = cx + math.cos(ang) * outer_r
                y1 = cy + math.sin(ang) * outer_r
                alpha = int(72 * intensity * rng.uniform(0.45, 1.0))
                d.line([(x0, y0), (x1, y1)], fill=(255, 224, 178, alpha), width=rng.choice([1, 2, 3]))
            frame_rgba = Image.alpha_composite(frame_rgba, overlay)
    elif shot.lighting_mood == "blood_moon":
        pulse = 0.5 + 0.5 * math.sin(t * 2.4)
        alpha = int(12 + 16 * pulse)
        glow = Image.new("RGBA", (w, h), (185, 24, 34, alpha))
        frame_rgba = Image.alpha_composite(frame_rgba, glow)
    elif shot.lighting_mood == "golden_dawn":
        bloom = 0.35 + 0.65 * math.sin(progress * math.pi)
        alpha = int(10 + 18 * bloom)
        warm = Image.new("RGBA", (w, h), (255, 214, 148, alpha))
        frame_rgba = Image.alpha_composite(frame_rgba, warm)
    return frame_rgba


def _render_shot_segment(
    shot: SceneShot,
    w: int,
    h: int,
    fps: int,
    settings: RenderSettings,
    vignette_mask: np.ndarray,
    work_dir: Path,
    out_mp4: Path,
) -> None:
    img, video_src = _resolve_shot_image(shot, w, h, work_dir, settings)
    if video_src is not None:
        _render_video_clip_segment(video_src, out_mp4, shot.duration_sec, w, h, fps)
        return

    assert img is not None
    # Slightly polish saturation/contrast to match crisp cel-shaded anime look
    img = ImageEnhance.Color(img).enhance(1.06)
    overscan = _cover_resize(img, w, h, overscan=1.15)
    particles = ParticleSystem(shot.particles, w, h, seed=hash(shot.id) & 0xFFFF)

    num_frames = max(1, int(round(shot.duration_sec * fps)))
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(fps),
        "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None

    caption_text = (shot.dialogue or shot.narration or "") if settings.captions_enabled else ""
    flash_type = shot.transition_in

    try:
        for fi in range(num_frames):
            progress = fi / max(1, num_frames - 1)
            t = fi / float(fps)

            frame_rgb = _camera_crop(overscan, w, h, progress, shot.camera_move, t)
            frame_rgb = _apply_grade_and_vignette(frame_rgb, shot.lighting_mood, vignette_mask)
            frame_rgba = particles.draw_onto(frame_rgb.convert("RGBA"), t)
            frame_rgba = _apply_anime_fx(frame_rgba, shot, progress, t)

            # Flash cut accent on dramatic combat entries
            if fi < 4 and flash_type in ("flash_white", "flash_crimson"):
                alpha = int(200 * (1.0 - fi / 4.0))
                fc = (255, 250, 240, alpha) if flash_type == "flash_white" else (225, 45, 38, alpha)
                fl = Image.new("RGBA", (w, h), fc)
                frame_rgba = Image.alpha_composite(frame_rgba, fl)
            elif fi < 6 and flash_type == "crossfade":
                alpha = int(220 * (1.0 - fi / 6.0))
                fade = Image.new("RGBA", (w, h), (10, 12, 20, alpha))
                frame_rgba = Image.alpha_composite(frame_rgba, fade)

            if caption_text:
                frame_rgba = _draw_caption(frame_rgba, caption_text)

            proc.stdin.write(frame_rgba.convert("RGB").tobytes())
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg segment encode failed for {shot.id} (exit {ret})")


async def render_project_video(
    project: StoryboardProject,
    settings: RenderSettings,
    outputs_dir: Path,
    progress_cb: Optional[Callable[[float, str], None]] = None,
) -> Tuple[Path, float]:
    w, h = target_dimensions(settings.aspect_ratio, settings.resolution)
    fps = settings.fps
    vignette_mask = _build_vignette(w, h)

    work_dir = outputs_dir / f"_work_{project.id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    segment_paths: List[Path] = []
    total_shots = max(1, len(project.shots))

    if progress_cb:
        progress_cb(0.05, "Synthesizing character dialogue, voices & SFX...")
    audio_wav = await build_project_audio(project, settings, work_dir)

    if progress_cb:
        progress_cb(0.20, f"Rendering {total_shots} anime shots at {w}x{h} ({fps} fps)...")

    for idx, shot in enumerate(project.shots):
        if progress_cb:
            progress_cb(
                0.22 + 0.66 * (idx / total_shots),
                f"Rendering shot {idx + 1}/{total_shots}: {shot.title} ({shot.duration_sec:.1f}s)",
            )
        seg_path = work_dir / f"seg_{idx:02d}.mp4"
        _render_shot_segment(shot, w, h, fps, settings, vignette_mask, work_dir, seg_path)
        segment_paths.append(seg_path)

    # Concatenate segments with frame-accurate hard cuts
    concat_file = work_dir / "concat.txt"
    concat_lines = [f"file '{p.resolve().as_posix()}'" for p in segment_paths]
    concat_file.write_text("\n".join(concat_lines), encoding="utf-8")

    silent_mp4 = work_dir / "video_silent.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-c", "copy", str(silent_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    out_mp4 = outputs_dir / f"{project.id}.mp4"
    if audio_wav and audio_wav.exists():
        if progress_cb:
            progress_cb(0.92, "Muxing final H.264/AAC MP4 with dialogue & SFX...")
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(silent_mp4),
                "-i", str(audio_wav),
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(silent_mp4),
                "-c", "copy", "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    total_duration = round(sum(s.duration_sec for s in project.shots), 2)
    if progress_cb:
        progress_cb(1.0, f"Render complete ({total_duration:.1f}s MP4)")
    return out_mp4, total_duration
