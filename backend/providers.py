from __future__ import annotations

import asyncio
import base64
import math
import os
import random
from pathlib import Path
from typing import List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageFilter

from .models import AspectRatio, ProviderStatus, SceneShot, StoryboardProject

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

    horizon_y = int(h * 0.62)
    for y in range(h):
        if y < horizon_y:
            t = y / max(1, horizon_y)
            col = _lerp_rgb(pal["sky_top"], pal["sky_mid"], t / 0.55) if t < 0.55 else _lerp_rgb(pal["sky_mid"], pal["horizon"], (t - 0.55) / 0.45)
        else:
            t = (y - horizon_y) / max(1, h - horizon_y)
            col = _lerp_rgb(pal["horizon"], pal["ground"], min(1.0, t * 1.15))
        draw.line([(0, y), (w, y)], fill=col)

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
    draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(*pal["accent"], 240))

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

    sil = (14, 16, 26, 240)
    if shot.shot_type == "symbolic_closeup":
        draw.line([(0, int(h * 0.62)), (int(w * 0.85), int(h * 0.54))], fill=(20, 22, 32, 255), width=max(10, w // 42))
        bx, by = int(w * 0.52), int(h * 0.44)
        br = int(min(w, h) * 0.12)
        draw.ellipse([bx - br, by - br, bx + br, by + int(br * 1.35)], fill=sil)
        draw.ellipse([bx + int(br * 0.15), by - int(br * 1.35), bx + int(br * 1.05), by - int(br * 0.45)], fill=sil)
        draw.polygon([(bx + br, by - br), (bx + int(br * 1.65), by - int(br * 0.72)), (bx + br, by - int(br * 0.55))], fill=sil)
        ex, ey = bx + int(br * 0.72), by - int(br * 0.92)
        er = max(5, br // 8)
        draw.ellipse([ex - er * 2, ey - er * 2, ex + er * 2, ey + er * 2], fill=(239, 68, 68, 120))
        draw.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(255, 110, 90, 255))
    elif shot.shot_type == "action_clash":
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
        fx = int(w * 0.5)
        fy = int(h * 0.84)
        fh = int(h * 0.26)
        fw = int(w * 0.095)
        draw.ellipse([fx - fw // 2, fy - fh - fw, fx + fw // 2, fy - fh], fill=sil)
        draw.polygon([(fx - fw, fy - fh), (fx + fw, fy - fh), (fx + int(fw * 1.6), fy), (fx - int(fw * 1.5), fy)], fill=sil)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="JPEG", quality=92)
    return out_path


def get_provider_statuses() -> List[ProviderStatus]:
    return [
        # Keyframe Image Providers
        ProviderStatus(
            id="demo_or_upload",
            name="Demo / Custom Uploads",
            mode="Built-in",
            kind="image",
            configured=True,
            detail="Uses included anime keyframes or your uploaded images/MP4 clips per shot.",
        ),
        ProviderStatus(
            id="local_atmospheric",
            name="Local Atmospheric Canvas",
            mode="Offline",
            kind="image",
            configured=True,
            detail="Zero-key stylized 9:16 anime backdrop synthesizer for quick previews.",
        ),
        ProviderStatus(
            id="gemini_imagen",
            name="Gemini Imagen API",
            mode="API",
            kind="image",
            configured=bool(os.getenv("GEMINI_API_KEY", "").strip()),
            detail="Generates high-detail 9:16 cel-shaded anime keyframes.",
            env_var="GEMINI_API_KEY",
        ),
        ProviderStatus(
            id="openai_image",
            name="OpenAI Image API",
            mode="API",
            kind="image",
            configured=bool(os.getenv("OPENAI_API_KEY", "").strip()),
            detail="Generates stylized vertical anime frames via gpt-image-1.",
            env_var="OPENAI_API_KEY",
        ),
        ProviderStatus(
            id="fal",
            name="Fal.ai Image (Flux)",
            mode="API",
            kind="image",
            configured=bool(os.getenv("FAL_KEY", "").strip()),
            detail="Fast anime keyframes via Fal REST endpoints.",
            env_var="FAL_KEY",
        ),
        # Real Image-to-Video (Character Motion!) Providers
        ProviderStatus(
            id="gemini_veo",
            name="Google Veo (Character Motion + Native Audio)",
            mode="I2V API",
            kind="video",
            configured=bool(os.getenv("GEMINI_API_KEY", "").strip()),
            detail="Animates characters, lip-sync dialogue, and native sound straight from keyframes or prompts.",
            env_var="GEMINI_API_KEY",
        ),
        ProviderStatus(
            id="fal_video",
            name="Fal.ai Video (Kling / Wan I2V)",
            mode="I2V API",
            kind="video",
            configured=bool(os.getenv("FAL_KEY", "").strip()),
            detail="Turns anime keyframes into moving character MP4 clips (walking, fighting, hair/cloak physics).",
            env_var="FAL_KEY",
        ),
        ProviderStatus(
            id="replicate_video",
            name="Replicate Video (Kling / Wan / Hailuo I2V)",
            mode="I2V API",
            kind="video",
            configured=bool(os.getenv("REPLICATE_API_TOKEN", "").strip()),
            detail="Runs community/hosted image-to-video models on Replicate for smooth character animation.",
            env_var="REPLICATE_API_TOKEN",
        ),
        # Voice TTS
        ProviderStatus(
            id="edge_tts",
            name="Edge Neural Voices (Multi-Character)",
            mode="Built-in Free",
            kind="tts",
            configured=True,
            detail="Distinct neural voices per anime character with automatic ambience ducking and SFX layering.",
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


def _image_to_data_uri(img_path: Path) -> str:
    ext = img_path.suffix.lower().lstrip(".") or "jpeg"
    mime = "jpeg" if ext == "jpg" else ext
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:image/{mime};base64,{b64}"


def _build_i2v_prompt(shot: SceneShot) -> str:
    base = (shot.motion_prompt or shot.video_prompt or shot.beat_summary).strip()
    if shot.dialogue:
        speaker = shot.speaker or (shot.characters[0] if shot.characters else "the character")
        base += f' {speaker} speaks the line aloud with natural anime lip movement and expression: "{shot.dialogue}"'
    return base


async def _animate_via_fal_video(shot: SceneShot, image_path: Path, out_mp4: Path) -> Tuple[bool, str]:
    fal_key = os.getenv("FAL_KEY", "").strip()
    if not fal_key:
        return False, "Set FAL_KEY in .env to animate characters with Fal.ai (Kling / Wan I2V)."
    model = os.getenv("FAL_VIDEO_MODEL", "fal-ai/kling-video/v2.1/master/image-to-video")
    payload = {
        "prompt": _build_i2v_prompt(shot),
        "image_url": _image_to_data_uri(image_path),
        "duration": "5" if shot.duration_sec <= 6.5 else "10",
    }
    headers = {"Authorization": f"Key {fal_key}", "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(f"https://queue.fal.run/{model}", headers=headers, json=payload)
        if resp.status_code not in (200, 201, 202):
            return False, f"Fal.ai error ({resp.status_code}): {resp.text[:220]}"
        job = resp.json()
        status_url = job.get("status_url")
        response_url = job.get("response_url")
        if not status_url or not response_url:
            vid_url = (job.get("video") or {}).get("url")
            if vid_url:
                vr = await client.get(vid_url)
                if vr.status_code == 200:
                    out_mp4.write_bytes(vr.content)
                    return True, "Animated via Fal.ai"
            return False, "Unexpected Fal.ai queue response."
        for _ in range(90):
            await asyncio.sleep(4)
            st = await client.get(status_url, headers=headers)
            if st.status_code != 200:
                continue
            status = st.json().get("status", "")
            if status == "COMPLETED":
                res = await client.get(response_url, headers=headers)
                vid_url = (res.json().get("video") or {}).get("url")
                if vid_url:
                    vr = await client.get(vid_url)
                    if vr.status_code == 200:
                        out_mp4.parent.mkdir(parents=True, exist_ok=True)
                        out_mp4.write_bytes(vr.content)
                        return True, "Animated via Fal.ai"
                return False, "Fal.ai finished without a video URL."
            if status in ("FAILED", "CANCELLED"):
                return False, f"Fal.ai job {status}."
    return False, "Timed out waiting for Fal.ai video generation."


async def _animate_via_gemini_veo(shot: SceneShot, image_path: Optional[Path], aspect: AspectRatio, out_mp4: Path) -> Tuple[bool, str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return False, "Set GEMINI_API_KEY in .env to animate characters & dialogue with Google Veo."
    model = os.getenv("GEMINI_VIDEO_MODEL", "veo-3.0-generate-preview")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:predictLongRunning"
    instance: dict = {"prompt": _build_i2v_prompt(shot)}
    if image_path and image_path.exists():
        ext = image_path.suffix.lower().lstrip(".")
        instance["image"] = {
            "bytesBase64Encoded": base64.b64encode(image_path.read_bytes()).decode("ascii"),
            "mimeType": "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}",
        }
    body = {
        "instances": [instance],
        "parameters": {"aspectRatio": aspect, "sampleCount": 1},
    }
    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(url, params={"key": api_key}, json=body)
        if resp.status_code not in (200, 201, 202):
            return False, f"Gemini Veo error ({resp.status_code}): {resp.text[:220]}"
        op_name = resp.json().get("name")
        if not op_name:
            return False, "Gemini Veo did not return an operation name."
        poll_url = f"https://generativelanguage.googleapis.com/v1beta/{op_name}"
        for _ in range(90):
            await asyncio.sleep(5)
            poll = await client.get(poll_url, params={"key": api_key})
            if poll.status_code != 200:
                continue
            data = poll.json()
            if data.get("done"):
                if data.get("error"):
                    return False, str(data["error"])
                samples = (
                    data.get("response", {})
                    .get("generateVideoResponse", {})
                    .get("generatedSamples", [])
                )
                if not samples:
                    return False, "Veo completed without returning a video sample."
                vid_uri = samples[0].get("video", {}).get("uri")
                if not vid_uri:
                    return False, "Veo video sample missing URI."
                vr = await client.get(vid_uri, params={"key": api_key}, follow_redirects=True)
                if vr.status_code == 200:
                    out_mp4.parent.mkdir(parents=True, exist_ok=True)
                    out_mp4.write_bytes(vr.content)
                    return True, "Animated via Google Veo"
                return False, f"Failed downloading Veo MP4 ({vr.status_code})."
    return False, "Timed out waiting for Google Veo."


async def _animate_via_replicate(shot: SceneShot, image_path: Path, out_mp4: Path) -> Tuple[bool, str]:
    token = os.getenv("REPLICATE_API_TOKEN", "").strip()
    if not token:
        return False, "Set REPLICATE_API_TOKEN in .env to animate characters with Replicate I2V."
    model = os.getenv("REPLICATE_VIDEO_MODEL", "wan-video/wan-2.2-i2v-fast")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    payload = {
        "input": {
            "prompt": _build_i2v_prompt(shot),
            "image": _image_to_data_uri(image_path),
        }
    }
    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(
            f"https://api.replicate.com/v1/models/{model}/predictions",
            headers=headers,
            json=payload,
        )
        if resp.status_code not in (200, 201):
            return False, f"Replicate error ({resp.status_code}): {resp.text[:220]}"
        pred = resp.json()
        poll_url = (pred.get("urls") or {}).get("get")
        if not poll_url:
            return False, "Replicate response missing polling URL."
        for _ in range(90):
            await asyncio.sleep(4)
            st = await client.get(poll_url, headers=headers)
            if st.status_code != 200:
                continue
            d = st.json()
            status = d.get("status")
            if status == "succeeded":
                out_url = d.get("output")
                if isinstance(out_url, list) and out_url:
                    out_url = out_url[0]
                if out_url:
                    vr = await client.get(out_url)
                    if vr.status_code == 200:
                        out_mp4.parent.mkdir(parents=True, exist_ok=True)
                        out_mp4.write_bytes(vr.content)
                        return True, "Animated via Replicate"
                return False, "Replicate succeeded without video URL."
            if status in ("failed", "canceled"):
                return False, f"Replicate prediction {status}: {d.get('error', '')}"
    return False, "Timed out waiting for Replicate video generation."


async def generate_shot_asset(
    project: StoryboardProject,
    shot: SceneShot,
    provider: str,
    upload_dir: Path,
) -> Tuple[Path, str]:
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

    render_local_atmospheric_frame(shot, out_path, aspect=aspect, resolution=resolution)
    return out_path, "generated_local"


async def animate_shot_to_video(
    project: StoryboardProject,
    shot: SceneShot,
    provider: str,
    upload_dir: Path,
) -> Tuple[Optional[Path], str]:
    """Animates a shot keyframe into a real moving MP4 clip using configured I2V API."""
    image_path = Path(shot.asset_path) if shot.asset_path and Path(shot.asset_path).exists() else None
    out_mp4 = upload_dir / f"{project.id}_{shot.id}_anim.mp4"

    if provider == "gemini_veo":
        ok, msg = await _animate_via_gemini_veo(shot, image_path, project.settings.aspect_ratio, out_mp4)
        return (out_mp4 if ok else None), msg

    if not image_path or image_path.suffix.lower() in (".mp4", ".mov", ".webm"):
        if not image_path:
            # Generate a starting keyframe first so I2V has an anchor frame
            fallback = upload_dir / f"{project.id}_{shot.id}.jpg"
            render_local_atmospheric_frame(shot, fallback, project.settings.aspect_ratio, project.settings.resolution)
            image_path = fallback

    if provider == "fal_video":
        ok, msg = await _animate_via_fal_video(shot, image_path, out_mp4)
        return (out_mp4 if ok else None), msg
    if provider == "replicate_video":
        ok, msg = await _animate_via_replicate(shot, image_path, out_mp4)
        return (out_mp4 if ok else None), msg

    return None, f"Unknown video provider: {provider}"
