from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import httpx

from .models import (
    CameraMove,
    CharacterSheet,
    LightingMood,
    ParticleEffect,
    RenderSettings,
    SceneShot,
    ShotType,
    StoryboardProject,
    StylePreset,
)

STYLE_PRESETS: Dict[str, StylePreset] = {
    "winter_cel_anime": StylePreset(
        id="winter_cel_anime",
        name="Cel-Shaded Winter Arc",
        description="High-budget 2D anime film look: deep midnight blues, lantern warmth, crimson clash, golden sunrise.",
        prompt_suffix=(
            "high-budget 2D cel-shaded Japanese anime film frame, painterly atmospheric background, "
            "crisp clean ink linework, cinematic depth of field, volumetric light shafts, zero text, zero subtitles"
        ),
        default_lighting="midnight_blue",
        default_particles="snow",
    ),
    "shonen_action": StylePreset(
        id="shonen_action",
        name="Shonen Action Burst",
        description="Bold dynamic angles, high-contrast energy sparks, intense combat lighting and crisp speed lines.",
        prompt_suffix=(
            "dynamic 2D shonen anime keyframe, dramatic foreshortening, intense rim lighting, "
            "energy sparks and impact debris, sharp cel-shading, zero text, zero subtitles"
        ),
        default_lighting="crimson_clash",
        default_particles="embers",
    ),
    "dark_fantasy": StylePreset(
        id="dark_fantasy",
        name="Gothic Blood Moon",
        description="Haunting nocturnal atmosphere with oversized crimson moons, drifting mist, and gothic architecture.",
        prompt_suffix=(
            "dark fantasy 2D anime film frame, painterly nocturnal forest and fog, crimson rim lighting, "
            "moody chiaroscuro shadows, clean line art, zero text, zero subtitles"
        ),
        default_lighting="blood_moon",
        default_particles="dust_motes",
    ),
    "neon_rain": StylePreset(
        id="neon_rain",
        name="Midnight Rain City",
        description="Rain-slicked rooftops, glowing cool-amber signage reflections, moody urban anime cinematography.",
        prompt_suffix=(
            "cinematic urban 2D anime film frame, wet reflective rooftops at night, falling rain streaks, "
            "subtle amber and cyan ambient bounce light, painterly depth, zero text, zero subtitles"
        ),
        default_lighting="neon_rain",
        default_particles="rain",
    ),
    "sakura_dawn": StylePreset(
        id="sakura_dawn",
        name="Twilight Sakura Drama",
        description="Emotional golden-hour sky, drifting blossoms, soft pastel clouds, nostalgic wide establishing shots.",
        prompt_suffix=(
            "emotional 2D Japanese anime drama film frame, painterly sunset clouds, drifting cherry blossom petals, "
            "soft lens bloom, delicate cel-shading, zero text, zero subtitles"
        ),
        default_lighting="dusk_amber",
        default_particles="petals",
    ),
}

DEFAULT_PALETTES = [
    "#94a3b8",
    "#f97316",
    "#e11d48",
    "#38bdf8",
    "#eab308",
    "#a3e635",
]

ROLE_VISUAL_HINTS = {
    "pale": "pale-skinned figure in a tailored crisp white winter coat",
    "white": "poised character wearing a flowing white coat with dark silver clasp",
    "cloak": "stoic dark-haired warrior in a long black traveler cloak with subtle crimson embroidery",
    "black": "calm warrior in a weathered charcoal-black haori cloak",
    "sword": "agile swordsman with a katana tucked neatly at the waist",
    "raven": "sleek black raven with faintly glowing scarlet eye",
    "crow": "dark crow perched with intense crimson gaze",
    "girl": "determined young woman in a patterned winter kimono haori and thick woven scarf",
    "boy": "spiky amber-haired young protector in a layered rust-orange winter jacket",
    "lantern": "young guardian holding a warm glowing paper lantern",
    "master": "composed veteran fighter with sharp eyes and dark layered robes",
    "demon": "menacing pale-eyed adversary radiating cold dark aura",
}

NEGATIVE_PROMPT_BASE = (
    "text, subtitles, captions, speech bubbles, watermark, logo, UI overlay, "
    "split screen, comic panels, blurry face, extra limbs, distorted hands, 3D plastic CGI"
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean_line(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip()


def _extract_speaker_and_dialogue(text: str) -> Tuple[str, str]:
    m = re.match(r"^([A-Z][A-Za-z0-9 _-]{1,22}):\s*[\"“]?(.+?)[\"”]?$", text.strip())
    if m:
        return m.group(1).strip(), m.group(2).strip()
    q = re.search(r"[\"“]([^\"”]{4,180})[\"”]", text)
    if q:
        return "", q.group(1).strip()
    return "", ""


def _infer_mood_and_particles(
    text: str,
    progress: float,
    preset: StylePreset,
) -> Tuple[LightingMood, ParticleEffect, str]:
    low = text.lower()
    if any(k in low for k in ["sunrise", "dawn", "morning", "golden", "wave goodbye", "farewell", "sunlight", "horizon", "warm light"]):
        return "golden_dawn", "dust_motes", "sunrise_swell"
    if any(k in low for k in ["crow", "raven", "caw"]):
        return "blood_moon", "snow" if "snow" in low else "dust_motes", "crow_caw"
    if any(k in low for k in ["blood moon", "red moon", "crimson moon", "eye glows", "illusion", "silence", "gaze"]):
        return "blood_moon", "snow" if "snow" in low else "dust_motes", "ominous_pulse"
    if any(k in low for k in ["clash", "blade", "sword", "katana", "steel", "fight", "battle", "strike"]):
        return "crimson_clash", "embers", "sword_clash"
    if any(k in low for k in ["fire", "flame", "explode", "explosion", "spark", "ember", "roar"]):
        return "crimson_clash", "embers", "fire_burst"
    if any(k in low for k in ["rain", "storm", "neon", "puddle", "rooftop", "thunder", "lightning"]):
        return "neon_rain", "rain", "thunder_rain"
    if any(k in low for k in ["petal", "sakura", "blossom", "spring", "cherry"]):
        return "dusk_amber", "petals", "gentle_chime"
    if any(k in low for k in ["walk", "footstep", "trail", "snow-covered", "step"]):
        return preset.default_lighting, preset.default_particles, "footsteps_snow"
    if any(k in low for k in ["lantern", "porch", "cabin", "hearth", "indoors", "shelter", "smile", "cheer", "friend"]):
        return "lantern_warm", "snow" if preset.default_particles == "snow" else preset.default_particles, "cabin_warm"
    if any(k in low for k in ["sunset", "dusk", "twilight", "evening"]):
        return "dusk_amber", preset.default_particles, "wind_soft"

    if progress >= 0.82:
        return "golden_dawn", "dust_motes", "sunrise_swell"
    if progress >= 0.65:
        return "blood_moon", preset.default_particles, "crow_caw"
    if progress >= 0.45:
        return "crimson_clash", "embers", "sword_clash"
    return preset.default_lighting, preset.default_particles, "wind_soft"


def _infer_shot_and_camera(text: str, idx: int, total: int) -> Tuple[ShotType, CameraMove, str]:
    low = text.lower()
    if idx == total - 1 or any(k in low for k in ["walks away", "walking away", "wave goodbye", "farewell", "leaves", "departs", "distant"]):
        return "rear_tracking_farewell", "slow_zoom_out", "hard_cut"
    if any(k in low for k in ["crow", "raven", "eye", "symbol", "moon looms", "close-up", "closeup", "ring"]):
        return "symbolic_closeup", "slow_zoom_in", "hard_cut"
    if any(k in low for k in ["clash", "strike", "blade", "attack", "explode", "grapple", "collide", "slash", "burst"]):
        return "action_clash", "impact_shake", "flash_crimson" if "fire" in low or "blood" in low else "hard_cut"
    if any(k in low for k in ["shocked", "gasp", "alarmed", "wide-eyed", "stare", "reaction", "look up", "tremble", "smile"]):
        return "reaction_closeup", "slow_zoom_in", "hard_cut"
    if any(k in low for k in ["face-to-face", "standoff", "confront", "across from", "crouch", "stance", "opposing"]):
        return "wide_confrontation", "pan_right" if idx % 2 == 0 else "pan_left", "hard_cut"
    if any(k in low for k in ["two", "together", "beside", "alongside", "leaning", "point"]):
        return "medium_two_shot", "pan_left" if idx % 2 == 0 else "slow_zoom_in", "hard_cut"
    if idx == 0:
        return "wide_establishing", "slow_zoom_in", "hard_cut"

    cycle: List[Tuple[ShotType, CameraMove]] = [
        ("wide_establishing", "slow_zoom_in"),
        ("medium_two_shot", "pan_left"),
        ("wide_confrontation", "pan_right"),
        ("reaction_closeup", "slow_zoom_in"),
    ]
    st, cm = cycle[idx % len(cycle)]
    return st, cm, "hard_cut"


def _infer_characters(script_text: str) -> List[CharacterSheet]:
    found_names: List[str] = []
    skip_words = {
        "Scene", "Shot", "Cut", "Int", "Ext", "Night", "Day", "Dawn", "Fade", "Act",
        "Exterior", "Interior", "Camera", "Sound", "Sfx", "Music", "Note", "Title",
        "The", "A", "An", "Then", "Suddenly", "Outside", "Inside", "Beneath", "Across",
        "Through", "Behind", "Above", "Silence", "Morning", "Winter", "Snow", "Fire",
        "Meanwhile", "Later", "Still", "Now", "When", "While", "Under", "Over",
    }

    # First check explicit "NAME:" dialogue lines and "Character:" roster declarations
    for line in script_text.splitlines():
        m = re.match(r"^\s*(?:\[?([A-Z][a-zA-Z0-9_-]{2,18})\]?):\s+", line)
        if m:
            candidate = m.group(1).strip()
            if candidate not in skip_words and candidate not in found_names:
                found_names.append(candidate)

    # Also detect capitalized character names repeated in prose
    capital_tokens = re.findall(r"\b([A-Z][a-z]{2,15})\b", script_text)
    counts: Dict[str, int] = {}
    for tok in capital_tokens:
        if tok in skip_words:
            continue
        counts[tok] = counts.get(tok, 0) + 1
    for tok, c in sorted(counts.items(), key=lambda x: -x[1]):
        if c >= 2 and tok not in found_names:
            found_names.append(tok)

    # Fallback archetypes if script uses pronouns/roles only
    if not found_names:
        found_names = ["Ren", "Kuro", "Hana"]

    sheets: List[CharacterSheet] = []
    for i, name in enumerate(found_names[:6]):
        # Look for nearby descriptive lines mentioning the character
        snippet = ""
        for sentence in re.split(r"[.!?\n]+", script_text):
            if name.lower() in sentence.lower():
                snippet += " " + sentence.lower()
        anchor_bits = []
        for kw, desc in ROLE_VISUAL_HINTS.items():
            if kw in snippet and desc not in anchor_bits:
                anchor_bits.append(desc)
        if not anchor_bits:
            fallback_roles = [
                "stoic dark-haired anime warrior in a tailored black cloak with subtle crimson embroidery",
                "pale antagonist in a crisp white winter coat with silver lapel clasp",
                "young amber-haired guardian in a warm rust-orange winter jacket",
                "determined dark-haired companion in a patterned rose haori and woven scarf",
                "agile scout in a deep slate traveling coat with layered scarf",
                "quiet sage in navy robes holding a soft warm lantern",
            ]
            anchor = fallback_roles[i % len(fallback_roles)]
        else:
            anchor = ", ".join(anchor_bits[:2])

        role = "protagonist" if i == 0 else ("antagonist" if i == 1 else "supporting")
        voice_rotation = [
            "en-US-AndrewNeural",
            "en-GB-RyanNeural",
            "en-US-AvaNeural",
            "en-US-EricNeural",
            "en-US-ChristopherNeural",
            "en-GB-SoniaNeural",
        ]
        # Prefer female voice if role hints suggest woman/girl
        v_id = "en-US-AvaNeural" if any(w in snippet for w in ("girl", "woman", "she ", "her ")) else voice_rotation[i % len(voice_rotation)]
        sheets.append(
            CharacterSheet(
                id=f"char_{i+1}",
                name=name,
                role=role,
                visual_anchor=anchor,
                palette=DEFAULT_PALETTES[i % len(DEFAULT_PALETTES)],
                signature_prop="katana" if "sword" in snippet or "blade" in snippet else "",
                voice_id=v_id,
            )
        )
    return sheets


def _split_script_into_beats(script_text: str) -> List[Tuple[str, str]]:
    """Splits raw script (screenplay, numbered scenes, or prose paragraphs) into (title, text) beats."""
    raw = script_text.strip()
    if not raw:
        return [("Opening Shot", "A lone figure stands beneath a silver moon in drifting snow.")]

    # Strategy 1: Explicit SCENE / SHOT headers or numbered headings
    header_pattern = re.compile(
        r"(?m)^\s*(?:SCENE|SHOT|BEAT|ACT|EXT\.|INT\.|\d+[\.\)])\s*([^\n]*)$"
    )
    matches = list(header_pattern.finditer(raw))
    if len(matches) >= 2:
        beats: List[Tuple[str, str]] = []
        for idx, m in enumerate(matches):
            start = m.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw)
            header = _clean_line(m.group(0)).lstrip("0123456789.) ")
            body = _clean_line(raw[start:end])
            if not body:
                body = header
            title = header[:42] if header else f"Shot {idx + 1}"
            beats.append((title, body))
        return beats[:18]

    # Strategy 2: Blank-line separated paragraphs
    paragraphs = [_clean_line(p) for p in re.split(r"\n\s*\n+", raw) if _clean_line(p)]
    if len(paragraphs) >= 3:
        beats = []
        for i, p in enumerate(paragraphs[:18]):
            words = p.split()
            title = " ".join(words[:4]).rstrip(",.;:")
            beats.append((title.title() if len(title) < 36 else title[:33] + "...", p))
        return beats

    # Strategy 3: Individual sentences / lines
    sentences = [_clean_line(s) for s in re.split(r"(?<=[.!?])\s+|\n+", raw) if len(_clean_line(s)) > 8]
    if not sentences:
        sentences = [raw]
    beats = []
    for i, s in enumerate(sentences[:18]):
        words = s.split()
        title = " ".join(words[:4]).rstrip(",.;:")
        beats.append((title.title() if len(title) < 36 else title[:33] + "...", s))
    return beats


def _build_prompts(
    beat_text: str,
    shot_type: ShotType,
    lighting: LightingMood,
    particles: ParticleEffect,
    camera_move: CameraMove,
    present_chars: List[CharacterSheet],
    preset: StylePreset,
) -> Tuple[str, str]:
    shot_labels = {
        "wide_establishing": "wide establishing vertical shot",
        "medium_two_shot": "medium two-shot framing",
        "wide_confrontation": "wide dramatic confrontation shot with foreground and background depth",
        "action_clash": "dynamic high-energy close action shot",
        "reaction_closeup": "emotional tight reaction close-up with shallow depth of field",
        "symbolic_closeup": "haunting symbolic extreme close-up",
        "rear_tracking_farewell": "wide rear-tracking closing shot walking toward the horizon",
    }
    mood_labels = {
        "midnight_blue": "deep midnight blue moonlit palette, crisp cool rim light",
        "lantern_warm": "warm glowing amber lantern light contrasting against cool night snow",
        "storm_indigo": "dark indigo storm lighting with silvery specular highlights",
        "crimson_clash": "intense crimson and amber explosion lighting contrasting cold icy blues",
        "blood_moon": "enormous glowing crimson blood moon dominating a stormy dark sky",
        "golden_dawn": "warm golden-hour sunrise palette of peach, amber, gold, and pale lavender",
        "dusk_amber": "soft twilight amber sky with luminous pastel clouds",
        "neon_rain": "wet reflective midnight rooftops with warm amber and cool cyan highlights",
    }
    particle_labels = {
        "snow": "soft drifting snowflakes catching the light",
        "embers": "flying glowing embers and battle sparks",
        "rain": "diagonal falling rain streaks and mist",
        "petals": "drifting cherry blossom petals",
        "dust_motes": "subtle luminous atmospheric dust motes",
        "none": "clean crisp air",
    }
    camera_labels = {
        "slow_zoom_in": "slow cinematic dolly push-in",
        "slow_zoom_out": "gentle slow pull-back reveal",
        "pan_left": "smooth horizontal pan left",
        "pan_right": "smooth horizontal pan right",
        "tilt_up": "vertical tilt upward",
        "tilt_down": "vertical tilt downward",
        "impact_shake": "handheld dynamic impact tremor with sharp motion energy",
        "static_breath": "locked tripod frame with subtle ambient breathing motion",
    }

    char_block = ""
    if present_chars:
        char_desc = "; ".join(f"{c.name} ({c.visual_anchor})" for c in present_chars)
        char_block = f"Characters: {char_desc}. "

    image_prompt = (
        f"Vertical 9:16 {shot_labels[shot_type]}. "
        f"{beat_text}. "
        f"{char_block}"
        f"Lighting: {mood_labels[lighting]}. "
        f"Atmosphere: {particle_labels[particles]}. "
        f"Style: {preset.prompt_suffix}."
    )
    video_prompt = (
        f"{image_prompt} "
        f"Camera motion: {camera_labels[camera_move]}. "
        f"Smooth 24fps anime motion, hair and cloak fluttering naturally, atmospheric particles drifting."
    )
    return image_prompt, video_prompt


def parse_script_local(
    title: str,
    script_text: str,
    style_preset: str = "winter_cel_anime",
    target_duration_sec: Optional[float] = None,
) -> StoryboardProject:
    preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["winter_cel_anime"])
    characters = _infer_characters(script_text)
    raw_beats = _split_script_into_beats(script_text)
    total = len(raw_beats)

    default_total = target_duration_sec or min(99.0, max(24.0, total * 6.0))
    per_shot_base = round(max(3.0, min(10.0, default_total / max(1, total))), 1)

    shots: List[SceneShot] = []
    for idx, (beat_title, beat_text) in enumerate(raw_beats):
        progress = idx / max(1, total - 1) if total > 1 else 0.0
        lighting, particles, sfx_cue = _infer_mood_and_particles(beat_text, progress, preset)
        shot_type, camera_move, transition = _infer_shot_and_camera(beat_text, idx, total)
        speaker, dialogue = _extract_speaker_and_dialogue(beat_text)

        present = [c for c in characters if c.name.lower() in beat_text.lower()]
        if not present and shot_type not in ("symbolic_closeup",):
            present = characters[:1]

        # Give climax clash punchy pacing and closing farewell a lingering beat
        duration = per_shot_base
        if shot_type == "action_clash":
            duration = max(3.0, round(per_shot_base * 0.85, 1))
        elif shot_type in ("symbolic_closeup", "rear_tracking_farewell"):
            duration = min(11.0, round(per_shot_base * 1.25, 1))

        img_prompt, vid_prompt = _build_prompts(
            beat_text=beat_text,
            shot_type=shot_type,
            lighting=lighting,
            particles=particles,
            camera_move=camera_move,
            present_chars=present,
            preset=preset,
        )

        motion_prompt = (
            f"Smooth 24fps anime character motion: {beat_text} "
            f"Hair and clothing fluttering in wind, natural blinking and subtle breathing"
            + (f", {speaker or 'character'} speaks aloud with expressive anime lip movement." if dialogue else ".")
        )
        shots.append(
            SceneShot(
                id=f"shot_{idx + 1:02d}",
                index=idx,
                title=beat_title or f"Shot {idx + 1}",
                beat_summary=beat_text,
                narration="" if dialogue else beat_text,
                dialogue=dialogue,
                speaker=speaker,
                characters=[c.name for c in present],
                shot_type=shot_type,
                duration_sec=duration,
                camera_move=camera_move,
                lighting_mood=lighting,
                particles=particles,
                transition_in=transition,  # type: ignore[arg-type]
                sfx_cue=sfx_cue,
                image_prompt=img_prompt,
                motion_prompt=motion_prompt,
                video_prompt=f"{img_prompt} {motion_prompt}",
                negative_prompt=NEGATIVE_PROMPT_BASE,
            )
        )

    pid = uuid.uuid4().hex[:10]
    ts = now_iso()
    arc_summary = (
        f"{len(shots)} vertical anime shots · {sum(s.duration_sec for s in shots):.1f}s runtime · "
        f"Style: {preset.name} · Hard-cut pacing with zero burned-in captions"
    )
    return StoryboardProject(
        id=pid,
        title=title.strip() or "Untitled Anime Story",
        script_text=script_text.strip(),
        style_preset=preset.id,
        arc_summary=arc_summary,
        characters=characters,
        shots=shots,
        settings=RenderSettings(
            style_preset=preset.id,
            captions_enabled=False,
        ),
        created_at=ts,
        updated_at=ts,
    )


async def parse_script_with_llm(
    title: str,
    script_text: str,
    style_preset: str = "winter_cel_anime",
    target_duration_sec: Optional[float] = None,
) -> StoryboardProject:
    """Uses Gemini or OpenAI API if configured; falls back gracefully to local parser."""
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["winter_cel_anime"])

    if not gemini_key and not openai_key:
        return parse_script_local(title, script_text, style_preset, target_duration_sec)

    system_prompt = (
        "You are an expert Japanese anime storyboard director creating vertical 9:16 story videos "
        "in the style of cinematic cel-shaded anime shorts (hard cuts, painterly backgrounds, dynamic "
        "color-grade arcs from cool night -> lantern warmth -> crimson clash -> golden sunrise, ZERO captions). "
        "Return ONLY valid JSON matching this schema:\n"
        '{"arc_summary": str, "characters": [{"id": str, "name": str, "role": str, "visual_anchor": str, "palette": str}], '
        '"shots": [{"title": str, "beat_summary": str, "narration": str, "dialogue": str, "speaker": str, '
        '"characters": [str], "shot_type": "wide_establishing|medium_two_shot|wide_confrontation|action_clash|reaction_closeup|symbolic_closeup|rear_tracking_farewell", '
        '"duration_sec": number, "camera_move": "slow_zoom_in|slow_zoom_out|pan_left|pan_right|tilt_up|tilt_down|impact_shake|static_breath", '
        '"lighting_mood": "midnight_blue|lantern_warm|storm_indigo|crimson_clash|blood_moon|golden_dawn|dusk_amber|neon_rain", '
        '"particles": "snow|embers|rain|petals|dust_motes|none", '
        '"transition_in": "hard_cut|crossfade|flash_white|flash_crimson", '
        '"sfx_cue": "wind_soft|cabin_warm|clash_impact|ominous_pulse|sunrise_swell|rain_thunder|gentle_chime", '
        '"image_prompt": str, "video_prompt": str}]}\n'
        f"Style anchor to append to prompts: {preset.prompt_suffix}. "
        f"Target total duration: {target_duration_sec or 48} seconds across 6 to 10 cohesive shots."
    )

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            if gemini_key:
                model = os.getenv("GEMINI_TEXT_MODEL", "gemini-2.5-flash")
                resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    params={"key": gemini_key},
                    json={
                        "contents": [
                            {"parts": [{"text": f"{system_prompt}\n\nSCRIPT TITLE: {title}\n\nSCRIPT:\n{script_text}"}]}
                        ],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.65},
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                raw_json = data["candidates"][0]["content"]["parts"][0]["text"]
            else:
                model = os.getenv("OPENAI_TEXT_MODEL", "gpt-4o-mini")
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    json={
                        "model": model,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": f"TITLE: {title}\n\nSCRIPT:\n{script_text}"},
                        ],
                    },
                )
                resp.raise_for_status()
                raw_json = resp.json()["choices"][0]["message"]["content"]

        parsed = json.loads(raw_json)
        chars = [CharacterSheet(**c) for c in parsed.get("characters", [])]
        shots: List[SceneShot] = []
        for idx, s in enumerate(parsed.get("shots", [])):
            shots.append(
                SceneShot(
                    id=f"shot_{idx + 1:02d}",
                    index=idx,
                    title=s.get("title", f"Shot {idx + 1}"),
                    beat_summary=s.get("beat_summary", ""),
                    narration=s.get("narration", ""),
                    dialogue=s.get("dialogue", ""),
                    speaker=s.get("speaker", ""),
                    characters=s.get("characters", []),
                    shot_type=s.get("shot_type", "wide_establishing"),
                    duration_sec=float(max(2.0, min(15.0, s.get("duration_sec", 6.0)))),
                    camera_move=s.get("camera_move", "slow_zoom_in"),
                    lighting_mood=s.get("lighting_mood", preset.default_lighting),
                    particles=s.get("particles", preset.default_particles),
                    transition_in=s.get("transition_in", "hard_cut"),
                    sfx_cue=s.get("sfx_cue", "wind_soft"),
                    image_prompt=s.get("image_prompt", ""),
                    video_prompt=s.get("video_prompt", ""),
                    negative_prompt=NEGATIVE_PROMPT_BASE,
                )
            )
        if not shots:
            return parse_script_local(title, script_text, style_preset, target_duration_sec)
        ts = now_iso()
        return StoryboardProject(
            id=uuid.uuid4().hex[:10],
            title=title.strip() or "Untitled Anime Story",
            script_text=script_text.strip(),
            style_preset=preset.id,
            arc_summary=parsed.get("arc_summary", f"{len(shots)} AI-directed anime shots"),
            characters=chars,
            shots=shots,
            settings=RenderSettings(style_preset=preset.id, captions_enabled=False),
            created_at=ts,
            updated_at=ts,
        )
    except Exception:
        return parse_script_local(title, script_text, style_preset, target_duration_sec)
