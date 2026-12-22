from __future__ import annotations

import base64
import math
import os
import random
from pathlib import Path
from typing import List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFilter

from .models import AspectRatio, LightingMood, ProviderStatus, SceneShot, StoryboardProject

MOOD_PALETTES = {
    "midnight_blue": {
        "sky_top": (10, 20, 42),
        "sky_mid": (24, 48, 86),
        "horizon": (52, 86, 128),
        "accent": (186, 224, 255),
        "ground": (180, 202, 228),
    },
    "lantern_warm": {
        "sky_top": (14, 22, 44),
        "sky_mid": (32, 46, 78),
        "horizon": (122, 78, 42),
        "accent": (255, 190, 92),
        "ground": (150, 165, 192),
    },
    "storm_indigo": {
        "sky_top": (16, 18, 42),
        "sky_mid": (34, 38, 76),
        "horizon": (66, 78, 126),
        "accent": (165, 180, 252),
        "ground": (132, 146, 178),
    },
    "crimson_clash": {
        "sky_top": (20, 14, 28),
        "sky_mid": (92, 24, 28),
        "horizon": (214, 78, 34),
        "accent": (255, 184, 77),
        "ground": (88, 66, 78),
    },
    "blood_moon": {
        "sky_top": (12, 14, 24),
        "sky_mid": (58, 16, 22),
        "horizon": (118, 28, 34),
        "accent": (239, 68, 68),
        "ground": (52, 46, 62),
    },
    "golden_dawn": {
        "sky_top": (118, 108, 152),
        "sky_mid": (236, 162, 118),
        "horizon": (255, 228, 164),
        "accent": (255, 248, 210),
        "ground": (238, 228, 216),
    },
    "dusk_amber": {
        "sky_top": (62, 52, 92),
        "sky_mid": (196, 112, 98),
        "horizon": (246, 192, 126),
        "accent": (255, 226, 175),
        "ground": (162, 138, 152),
    },
    "neon_rain": {
        "sky_top": (12, 18, 34),
        "sky_mid": (26, 44, 72),
        "horizon": (42, 96, 116),
        "accent": (251, 191, 36),
        "ground": (34, 46, 64),
    },
}


def target_dimensions(aspect: AspectRatio, resolution: str = "720p") -> Tuple[int, int]:
    if aspect == "16:9":
        return (1920, 1080) if resolution == "1080p" else (1280, 720)
    if aspect == "1:1":
        return (1080, 1080) if resolution == "1080p" else (720, 720)
    return (1080, 1920) if resolution == "1080p" else (720, 1280)


def _lerp_rgb(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def render_local_atmospheric_frame(
    shot: SceneShot,
    out_path: Path,
    aspect: AspectRatio = "9:16",
    resolution: str = "720p",
) -> Path:
    """Zero-API-key stylized anime atmosphere generator for instant storyboard preview & offline renders."""
    w, h = target_dimensions(aspect, resolution)
    pal = MOOD_PALETTES.get(shot.lighting_mood, MOOD_PALETTES["midnight_blue"])
    rng = random.Random(hash(shot.id + shot.title) & 0xFFFFFFFF)

    img = Image.new("RGB", (w, h), pal["sky_top"])
    draw = ImageDraw.Draw(img, "RGBA")

    # Smooth 3-stop painterly sky gradient
    horizon_y = int(h * 0.62)
    for y in range(h):
        if y < horizon_y:
            t = y / max(1, horizon_y)
            if t < 0.55:
                col = _lerp_rgb(pal["sky_top"], pal["sky_mid"], t / 0.55)
            else:
                col = _lerp_rgb(pal["sky_mid"], pal["horizon"], (t - 0.55) / 0.45)
        else:
            t = (y - horizon_y) / max(1, h - horizon_y)
            col = _lerp_rgb(pal["horizon"], pal["ground"], min(1.0, t * 1.15))
        draw.line([(0, y), (w, y)], fill=col)

    # Celestial focal disc (full moon / crimson blood moon / sunrise sun)
    cx = int(w * (0.52 if shot.lighting_mood in ("blood_moon", "midnight_blue") else 0.42))
    cy = int(h * (0.28 if shot.lighting_mood == "blood_moon" else (0.52 if shot.lighting_mood == "golden_dawn" else 0.24)))
    rad = int(min(w, h) * (0.24 if shot.lighting_mood == "blood_moon" else 0.16))

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    for k in range(5, 0, -1):
        rr = rad + k * int(min(w, h) * 0.045)
        alpha = max(12, 58 - k * 9)
        gdraw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(*pal["accent"], alpha))
    gdraw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(*pal["accent"], 235))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(4, min(w, h) // 160)))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")

    # Sharp celestial core
    draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(*pal["accent"], 240))

    # Distant layered mountain silhouettes
    for layer in range(3):
        base_y = horizon_y + int((layer - 1) * h * 0.045)
        pts = [(0, h), (0, base_y)]
        steps = 8
        for s in range(steps + 1):
            px = int(w * s / steps)
            py = base_y - rng.randint(int(h * 0.03), int(h * (0.14 - layer * 0.028)))
            pts.append((px, py))
        pts.append((w, h))
        tint = _lerp_rgb(pal["sky_top"], pal["horizon"], 0.15 + layer * 0.12)
        draw.polygon(pts, fill=(*tint, 215))

    # Tall framing cedar pines for anime depth
    pine_color = _lerp_rgb(pal["sky_top"], (8, 12, 18), 0.55)
    for side in (-1, 1):
        for i in range(3):
            tx = int(w * (0.08 + i * 0.09)) if side == -1 else int(w * (0.92 - i * 0.09))
            tw = int(w * (0.045 - i * 0.008))
            top_y = int(h * (0.08 + i * 0.11))
            draw.rectangle([tx - tw // 3, top_y + 40, tx + tw // 3, h], fill=(*pine_color, 235))
            for tier in range(6):
                ty = top_y + tier * int(h * 0.09)
                bw = int(tw * (2.6 + tier * 0.55))
                draw.polygon([(tx, ty - 28), (tx - bw, ty + 48), (tx + bw, ty + 48)], fill=(*pine_color, 230))

    # Dramatic silhouette subject matching shot_type
    sil = (14, 16, 26, 240)
    if shot.shot_type == "symbolic_closeup":
        # Branch & raven silhouette
        draw.line([(0, int(h * 0.62)), (int(w * 0.85), int(h * 0.54))], fill=(20, 22, 32, 255), width=max(10, w // 42))
        bx, by = int(w * 0.52), int(h * 0.44)
        br = int(min(w, h) * 0.12)
        draw.ellipse([bx - br, by - br, bx + br, by + int(br * 1.35)], fill=sil)
        draw.ellipse([bx + int(br * 0.15), by - int(br * 1.35), bx + int(br * 1.05), by - int(br * 0.45)], fill=sil)
        draw.polygon([(bx + br, by - br), (bx + int(br * 1.65), by - int(br * 0.72)), (bx + br, by - int(br * 0.55))], fill=sil)
        # Glowing crimson eye
        ex, ey = bx + int(br * 0.72), by - int(br * 0.92)
        er = max(5, br // 8)
        draw.ellipse([ex - er * 2, ey - er * 2, ex + er * 2, ey + er * 2], fill=(239, 68, 68, 120))
        draw.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(255, 110, 90, 255))
    elif shot.shot_type == "action_clash":
        # Crossed energy blades & burst
        mid_x, mid_y = w // 2, int(h * 0.48)
        draw.line([(int(w * 0.12), int(h * 0.82)), (int(w * 0.86), int(h * 0.18))], fill=(255, 225, 150, 235), width=max(4, w // 120))
        draw.line([(int(w * 0.88), int(h * 0.82)), (int(w * 0.14), int(h * 0.18))], fill=(255, 145, 72, 235), width=max(4, w // 120))
        for r_idx in range(14):
            ang = r_idx * (2 * math.pi / 14) + rng.uniform(-0.1, 0.1)
            dist = rng.uniform(0.14, 0.45) * min(w, h)
            draw.line(
                [(mid_x, mid_y), (mid_x + math.cos(ang) * dist, mid_y + math.sin(ang) * dist)],
                fill=(255, 210, 120, 190),
                width=max(2, w // 220),
            )
        draw.ellipse([mid_x - 36, mid_y - 36, mid_x + 36, mid_y + 36], fill=(255, 244, 214, 245))
    elif shot.shot_type == "wide_confrontation":
        for sx, scale in ((0.30, 0.92), (0.72, 1.0)):
            fx = int(w * sx)
            fy = int(h * 0.78)
            fh = int(h * 0.24 * scale)
            fw = int(w * 0.09 * scale)
            draw.ellipse([fx - fw // 2, fy - fh - fw, fx + fw // 2, fy - fh], fill=sil)
            draw.polygon([(fx - fw, fy - fh), (fx + fw, fy - fh), (fx + int(fw * 1.45), fy), (fx - int(fw * 1.45), fy)], fill=sil)
    else:
        # Lone cloaked silhouette walking toward the horizon/moon
        fx = int(w * 0.5)
        fy = int(h * 0.84)
        fh = int(h * 0.26)
        fw = int(w * 0.095)
        draw.ellipse([fx - fw // 2, fy - fh - fw, fx + fw // 2, fy - fh], fill=sil)
        draw.polygon([(fx - fw, fy - fh), (fx + fw, fy - fh), (fx + int(fw * 1.6), fy), (fx - int(fw * 1.5), fy)], fill=sil)

    # Subtle falling particles baked lightly (live moving particles added in FFmpeg render too)
    for _ in range(42):
        px = rng.randint(0, w)
        py = rng.randint(0, h)
        pr = rng.randint(2, max(4, w // 140))
        pcol = (255, 190, 110, 175) if shot.lighting_mood == "crimson_clash" else (245, 250, 255, 130)
        draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=pcol)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="JPEG", quality=92)
    return out_path


def get_provider_statuses() -> List[ProviderStatus]:
    return [
        ProviderStatus(
            id="demo_or_upload",
            name="Demo / Custom Frames",
            mode="Built-in",
            configured=True,
            detail="Uses pre-generated anime keyframes, uploaded images/MP4 clips, or falls back to local atmospheric rendering.",
        ),
        ProviderStatus(
            id="local_atmospheric",
            name="Local Atmospheric Canvas",
            mode="Offline",
            configured=True,
            detail="Instant zero-key stylized 9:16 anime backdrop synthesizer with silhouettes, moonlight, and mood palettes.",
        ),
        ProviderStatus(
            id="gemini_imagen",
            name="Gemini Imagen API",
            mode="API",
            configured=bool(os.getenv("GEMINI_API_KEY", "").strip()),
            detail="Generates high-detail 9:16 cel-shaded anime keyframes using Google Imagen.",
            env_var="GEMINI_API_KEY",
        ),
        ProviderStatus(
            id="openai_image",
            name="OpenAI Image API",
            mode="API",
            configured=bool(os.getenv("OPENAI_API_KEY", "").strip()),
            detail="Generates stylized vertical anime frames via gpt-image-1 / DALL-E.",
            env_var="OPENAI_API_KEY",
        ),
        ProviderStatus(
            id="replicate",
            name="Replicate (Flux / Video)",
            mode="API",
            configured=bool(os.getenv("REPLICATE_API_TOKEN", "").strip()),
            detail="Runs Flux anime LoRAs or image-to-video models (Kling/Wan/Minimax) on Replicate.",
            env_var="REPLICATE_API_TOKEN",
        ),
        ProviderStatus(
            id="fal",
            name="Fal.ai (Flux / Kling)",
            mode="API",
            configured=bool(os.getenv("FAL_KEY", "").strip()),
            detail="Fast anime keyframe & image-to-video generation via Fal REST endpoints.",
            env_var="FAL_KEY",
        ),
        ProviderStatus(
            id="comfyui",
            name="Local ComfyUI Server",
            mode="Self-Hosted",
            configured=bool(os.getenv("COMFYUI_URL", "").strip()),
            detail="Connects to your own local ComfyUI workflow endpoint (AnimateDiff / Flux / SDXL Anime).",
            env_var="COMFYUI_URL",
        ),
    ]


async def _generate_via_gemini_imagen(prompt: str, aspect: AspectRatio, out_path: Path) -> bool:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return False
    model = os.getenv("GEMINI_IMAGE_MODEL", "imagen-3.0-generate-002")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:predict"
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            url,
            params={"key": api_key},
            json={
                "instances": [{"prompt": prompt}],
                "parameters": {"sampleCount": 1, "aspectRatio": aspect},
            },
        )
        if resp.status_code != 200:
            return False
        preds = resp.json().get("predictions", [])
        if not preds:
            return False
        b64 = preds[0].get("bytesBase64Encoded")
        if not b64:
            return False
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(base64.b64decode(b64))
        return True


async def _generate_via_openai_image(prompt: str, aspect: AspectRatio, out_path: Path) -> bool:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return False
    size = "1024x1536" if aspect == "9:16" else ("1536x1024" if aspect == "16:9" else "1024x1024")
    model = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
    async with httpx.AsyncClient(timeout=90.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/images/generations",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": model, "prompt": prompt, "size": size, "n": 1},
        )
        if resp.status_code != 200:
            return False
        data = resp.json().get("data", [])
        if not data:
            return False
        if data[0].get("b64_json"):
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(base64.b64decode(data[0]["b64_json"]))
            return True
        if data[0].get("url"):
            img_resp = await client.get(data[0]["url"])
            if img_resp.status_code == 200:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(img_resp.content)
                return True
    return False


async def _generate_via_fal(prompt: str, aspect: AspectRatio, out_path: Path) -> bool:
    fal_key = os.getenv("FAL_KEY", "").strip()
    if not fal_key:
        return False
    model = os.getenv("FAL_IMAGE_MODEL", "fal-ai/flux/schnell")
    image_size = "portrait_16_9" if aspect == "9:16" else ("landscape_16_9" if aspect == "16:9" else "square_hd")
    async with httpx.AsyncClient(timeout=90.0) as client:
        resp = await client.post(
            f"https://fal.run/{model}",
            headers={"Authorization": f"Key {fal_key}"},
            json={"prompt": prompt, "image_size": image_size},
        )
        if resp.status_code != 200:
            return False
        images = resp.json().get("images", [])
        if not images or not images[0].get("url"):
            return False
        img_resp = await client.get(images[0]["url"])
        if img_resp.status_code == 200:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(img_resp.content)
            return True
    return False


async def generate_shot_asset(
    project: StoryboardProject,
    shot: SceneShot,
    provider: str,
    upload_dir: Path,
) -> Tuple[Path, str]:
    """Generates or synthesizes an asset for a single shot; returns (path, asset_kind)."""
    out_path = upload_dir / f"{project.id}_{shot.id}.jpg"
    aspect = project.settings.aspect_ratio
    resolution = project.settings.resolution

    if provider == "gemini_imagen":
        if await _generate_via_gemini_imagen(shot.image_prompt, aspect, out_path):
            return out_path, "image"
    elif provider == "openai_image":
        if await _generate_via_openai_image(shot.image_prompt, aspect, out_path):
            return out_path, "image"
    elif provider == "fal":
        if await _generate_via_fal(shot.image_prompt, aspect, out_path):
            return out_path, "image"

    # Always guarantees a playable visual asset via offline atmospheric renderer
    render_local_atmospheric_frame(shot, out_path, aspect=aspect, resolution=resolution)
    return out_path, "generated_local"
