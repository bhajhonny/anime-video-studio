from __future__ import annotations

import math
import os
import subprocess
import wave
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from .models import RenderSettings, SceneShot, StoryboardProject

SAMPLE_RATE = 44100


def _soft_noise(n: int, rng: np.random.Generator, alpha: float = 0.04) -> np.ndarray:
    white = rng.standard_normal(n).astype(np.float32)
    out = np.empty_like(white)
    acc = 0.0
    for i in range(n):
        acc = acc * (1.0 - alpha) + white[i] * alpha
        out[i] = acc
    peak = float(np.max(np.abs(out))) + 1e-6
    return out / peak


def _smooth_env(n: int, fade_in_s: float = 0.25, fade_out_s: float = 0.35) -> np.ndarray:
    env = np.ones(n, dtype=np.float32)
    fi = min(int(fade_in_s * SAMPLE_RATE), n // 2)
    fo = min(int(fade_out_s * SAMPLE_RATE), n // 2)
    if fi > 1:
        env[:fi] = np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 1:
        env[-fo:] = np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return env


def _add_snow_footsteps(buf: np.ndarray, rng: np.random.Generator, dur_sec: float) -> None:
    """Rhythmic muffled crunching footsteps in deep winter snow."""
    step_interval = 0.78
    t_step = 0.35
    step_len = int(0.24 * SAMPLE_RATE)
    while t_step < dur_sec - 0.3:
        idx = int(t_step * SAMPLE_RATE)
        end = min(len(buf), idx + step_len)
        ln = end - idx
        if ln > 100:
            st = np.linspace(0.0, ln / SAMPLE_RATE, ln, dtype=np.float32)
            crunch = _soft_noise(ln, rng, alpha=0.28) * np.maximum(0.0, np.sin(math.pi * st / (ln / SAMPLE_RATE))) ** 1.4
            thud = np.sin(2 * math.pi * 68.0 * st) * np.exp(-st * 22.0)
            buf[idx:end] += crunch * 0.22 + thud * 0.14
        t_step += step_interval + rng.uniform(-0.06, 0.08)


def _add_sword_clash(buf: np.ndarray, rng: np.random.Generator, dur_sec: float) -> None:
    """Crisp metallic anime katana clang, ringovertone shimmer, and impact boom."""
    hits = [0.22, min(dur_sec * 0.48, dur_sec - 0.8), min(dur_sec * 0.74, dur_sec - 0.5)]
    for hit_t in hits:
        if hit_t <= 0 or hit_t >= dur_sec - 0.25:
            continue
        idx = int(hit_t * SAMPLE_RATE)
        ln = min(int(1.35 * SAMPLE_RATE), len(buf) - idx)
        if ln < 200:
            continue
        ht = np.linspace(0.0, ln / SAMPLE_RATE, ln, dtype=np.float32)
        # Sub-bass impact punch
        freq = 135.0 * np.exp(-ht * 5.2) + 38.0
        boom = np.sin(2 * math.pi * np.cumsum(freq) / SAMPLE_RATE) * np.exp(-ht * 4.1)
        # Metallic katana harmonic ring (inharmonic steel overtones)
        ring = (
            0.40 * np.sin(2 * math.pi * 1920.0 * ht)
            + 0.28 * np.sin(2 * math.pi * 2765.0 * ht)
            + 0.20 * np.sin(2 * math.pi * 3890.0 * ht)
            + 0.14 * np.sin(2 * math.pi * 5110.0 * ht)
        ) * np.exp(-ht * 5.8)
        sparks = _soft_noise(ln, rng, alpha=0.55) * np.exp(-ht * 16.0)
        buf[idx : idx + ln] += boom * 0.36 + ring * 0.24 + sparks * 0.42


def _add_fire_burst(buf: np.ndarray, rng: np.random.Generator, dur_sec: float) -> None:
    """Roaring flame whoosh and crackling embers."""
    idx = int(min(0.35, dur_sec * 0.15) * SAMPLE_RATE)
    ln = min(int(2.2 * SAMPLE_RATE), len(buf) - idx)
    if ln > 200:
        ft = np.linspace(0.0, ln / SAMPLE_RATE, ln, dtype=np.float32)
        env = np.maximum(0.0, np.sin(math.pi * np.clip(ft / (ln / SAMPLE_RATE), 0.0, 1.0))) ** 0.7
        roar = _soft_noise(ln, rng, alpha=0.07) * env * 0.34
        crackle = _soft_noise(ln, rng, alpha=0.65) * (rng.random(ln) > 0.996).astype(np.float32) * 0.65
        buf[idx : idx + ln] += roar + crackle


def _add_crow_caw(buf: np.ndarray, rng: np.random.Generator, dur_sec: float) -> None:
    """Stylized haunting anime raven double-caw call."""
    for start_s in (0.38, 1.02):
        if start_s >= dur_sec - 0.5:
            continue
        idx = int(start_s * SAMPLE_RATE)
        ln = min(int(0.46 * SAMPLE_RATE), len(buf) - idx)
        if ln < 200:
            continue
        ct = np.linspace(0.0, ln / SAMPLE_RATE, ln, dtype=np.float32)
        f0 = 640.0 - 210.0 * (ct / (ln / SAMPLE_RATE)) + 45.0 * np.sin(2 * math.pi * 24.0 * ct)
        phase = 2 * math.pi * np.cumsum(f0) / SAMPLE_RATE
        # Saw-like raspy timbre
        tone = 0.55 * np.sin(phase) + 0.30 * np.sin(2 * phase) + 0.20 * np.sin(3 * phase)
        rasp = 0.65 + 0.35 * np.sin(2 * math.pi * 48.0 * ct)
        noise = _soft_noise(ln, rng, alpha=0.35) * 0.22
        env = np.maximum(0.0, np.sin(math.pi * ct / (ln / SAMPLE_RATE))) ** 0.75
        buf[idx : idx + ln] += (tone * rasp * 0.14 + noise * 0.16) * env


def _add_thunder_rain(buf: np.ndarray, rng: np.random.Generator, dur_sec: float) -> None:
    idx = int(min(0.6, dur_sec * 0.2) * SAMPLE_RATE)
    ln = min(int(2.4 * SAMPLE_RATE), len(buf) - idx)
    if ln > 200:
        tt = np.linspace(0.0, ln / SAMPLE_RATE, ln, dtype=np.float32)
        crack = _soft_noise(ln, rng, alpha=0.05) * np.exp(-tt * 1.45) * 0.45
        rumble = np.sin(2 * math.pi * 42.0 * tt) * np.exp(-tt * 1.2) * 0.24
        buf[idx : idx + ln] += crack + rumble


def _synth_shot_bed(shot: SceneShot, rng: np.random.Generator, dur_sec: Optional[float] = None) -> np.ndarray:
    duration = max(1.0, float(dur_sec if dur_sec is not None else shot.duration_sec))
    n = int(duration * SAMPLE_RATE)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    buf = np.zeros(n, dtype=np.float32)

    mood = shot.lighting_mood
    cue = shot.sfx_cue

    # Mood ambience bed
    if mood in ("midnight_blue", "storm_indigo", "blood_moon"):
        wind = _soft_noise(n, rng, alpha=0.018)
        mod = 0.6 + 0.4 * np.sin(2 * math.pi * 0.22 * t)
        buf += wind * mod * 0.14
        drone = 0.068 * np.sin(2 * math.pi * 73.42 * t) + 0.044 * np.sin(2 * math.pi * 110.0 * t)
        buf += drone * (0.75 + 0.25 * np.sin(2 * math.pi * 0.14 * t))
    elif mood == "lantern_warm":
        wind = _soft_noise(n, rng, alpha=0.012) * 0.07
        pad = (
            0.058 * np.sin(2 * math.pi * 98.0 * t)
            + 0.040 * np.sin(2 * math.pi * 146.83 * t)
            + 0.025 * np.sin(2 * math.pi * 246.94 * t)
        )
        buf += wind + pad
    elif mood == "crimson_clash":
        wind = _soft_noise(n, rng, alpha=0.06) * 0.11
        pulse = 0.10 * np.sin(2 * math.pi * 55.0 * t) * (0.65 + 0.35 * np.sin(2 * math.pi * 2.1 * t))
        buf += wind + pulse
    elif mood == "neon_rain":
        rain = _soft_noise(n, rng, alpha=0.14) * 0.12
        drone = 0.052 * np.sin(2 * math.pi * 82.41 * t) + 0.032 * np.sin(2 * math.pi * 123.47 * t)
        buf += rain + drone
    elif mood in ("golden_dawn", "dusk_amber"):
        swell = np.clip(t / max(1.0, duration * 0.52), 0.20, 1.0)
        chord = (
            0.064 * np.sin(2 * math.pi * 146.83 * t)
            + 0.048 * np.sin(2 * math.pi * 220.0 * t)
            + 0.034 * np.sin(2 * math.pi * 369.99 * t)
            + 0.022 * np.sin(2 * math.pi * 440.0 * t)
        )
        breeze = _soft_noise(n, rng, alpha=0.015) * 0.045
        buf += (chord * swell) + breeze
    else:
        buf += _soft_noise(n, rng, alpha=0.02) * 0.08

    # Layered SFX cues
    if cue == "footsteps_snow":
        _add_snow_footsteps(buf, rng, duration)
    elif cue == "sword_clash":
        _add_sword_clash(buf, rng, duration)
        _add_fire_burst(buf, rng, duration)
    elif cue == "fire_burst":
        _add_fire_burst(buf, rng, duration)
    elif cue == "crow_caw":
        _add_crow_caw(buf, rng, duration)
        heartbeat = np.exp(-((t % 1.32) * 14.0)) * np.sin(2 * math.pi * 52.0 * t) * 0.22
        buf += heartbeat
    elif cue == "ominous_pulse":
        heartbeat = np.exp(-((t % 1.35) * 14.0)) * np.sin(2 * math.pi * 52.0 * t) * 0.24
        buf += heartbeat
    elif cue == "thunder_rain":
        _add_thunder_rain(buf, rng, duration)

    if cue == "gentle_chime" or mood == "golden_dawn":
        chime_t = np.clip(t - 0.35, 0.0, None)
        mask = (t >= 0.35).astype(np.float32)
        chime = np.sin(2 * math.pi * 880.0 * chime_t) * np.exp(-chime_t * 2.1) * 0.042 * mask
        buf += chime

    return buf * _smooth_env(n, fade_in_s=0.22, fade_out_s=0.30)


def generate_cinematic_ambience(project: StoryboardProject, out_wav: Path) -> Path:
    rng = np.random.default_rng(42)
    segments = [_synth_shot_bed(shot, rng) for shot in project.shots]
    if not segments:
        segments = [np.zeros(SAMPLE_RATE * 2, dtype=np.float32)]

    audio = np.concatenate(segments)
    peak = float(np.max(np.abs(audio)))
    if peak > 0.01:
        audio = audio * (0.76 / peak)

    stereo = np.stack([audio, audio], axis=1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return out_wav


def _resolve_character_voice(
    shot: SceneShot,
    project: StoryboardProject,
    default_voice: str,
) -> tuple[str, str]:
    speaker = (shot.speaker or "").strip().lower()
    if speaker:
        for ch in project.characters:
            if ch.name.strip().lower() == speaker:
                return ch.voice_id or default_voice, ch.voice_rate or "+0%"
    if shot.dialogue and shot.characters:
        first = shot.characters[0].strip().lower()
        for ch in project.characters:
            if ch.name.strip().lower() == first:
                return ch.voice_id or default_voice, ch.voice_rate or "+0%"
    return default_voice, "+0%"


async def _synthesize_edge_tts_line(text: str, voice: str, rate: str, out_mp3: Path) -> bool:
    try:
        import edge_tts

        communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate or "+0%")
        await communicate.save(str(out_mp3))
        return out_mp3.exists() and out_mp3.stat().st_size > 200
    except Exception:
        return False


def _extract_audio_to_pcm(media_path: Path) -> Optional[np.ndarray]:
    wav_tmp = media_path.with_suffix(".tmp.wav")
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(media_path),
                "-vn", "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "wav", str(wav_tmp),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if not wav_tmp.exists() or wav_tmp.stat().st_size < 100:
            wav_tmp.unlink(missing_ok=True)
            return None
        with wave.open(str(wav_tmp), "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            arr = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
        wav_tmp.unlink(missing_ok=True)
        return arr
    except Exception:
        wav_tmp.unlink(missing_ok=True)
        return None


def _duck_envelope(length: int, speech_start: int, speech_end: int, duck_gain: float = 0.28) -> np.ndarray:
    """Smoothly lowers background ambience during spoken character dialogue."""
    env = np.ones(length, dtype=np.float32)
    ramp = int(0.18 * SAMPLE_RATE)
    s0 = max(0, speech_start - ramp)
    s1 = min(length, speech_start)
    e0 = max(0, speech_end)
    e1 = min(length, speech_end + ramp)
    if s1 > s0:
        env[s0:s1] = np.linspace(1.0, duck_gain, s1 - s0, dtype=np.float32)
    if e0 > s1:
        env[s1:e0] = duck_gain
    if e1 > e0:
        env[e0:e1] = np.linspace(duck_gain, 1.0, e1 - e0, dtype=np.float32)
    return env


async def build_project_audio(
    project: StoryboardProject,
    settings: RenderSettings,
    work_dir: Path,
) -> Optional[Path]:
    if settings.audio_mode == "silent":
        return None

    out_wav = work_dir / "master_audio.wav"
    if settings.audio_mode == "cinematic_ambience":
        # Even in ambience mode, preserve native audio from animated MP4 video shots if present
        rng = np.random.default_rng(42)
        segs: List[np.ndarray] = []
        for shot in project.shots:
            target_n = int(max(1.0, shot.duration_sec) * SAMPLE_RATE)
            bed = _synth_shot_bed(shot, rng, shot.duration_sec)
            if shot.asset_kind == "video" and shot.asset_path and Path(shot.asset_path).exists():
                native = _extract_audio_to_pcm(Path(shot.asset_path))
                if native is not None and len(native) > 200:
                    fit = native[:target_n]
                    bed[: len(fit)] = bed[: len(fit)] * 0.45 + fit * 0.85
            segs.append(bed)
        audio = np.concatenate(segs) if segs else np.zeros(SAMPLE_RATE, dtype=np.float32)
        peak = float(np.max(np.abs(audio)))
        if peak > 0.01:
            audio = audio * (0.78 / peak)
        stereo = np.stack([audio, audio], axis=1)
        pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(pcm.tobytes())
        return out_wav

    # Multi-character dialogue + SFX + automatic ducking
    rng = np.random.default_rng(42)
    master_segments: List[np.ndarray] = []
    default_voice = settings.voice_name or os.getenv("TTS_VOICE", "en-US-GuyNeural")

    for shot in project.shots:
        spoken = (shot.dialogue or shot.narration or "").strip()
        vo: Optional[np.ndarray] = None
        if spoken:
            voice_id, voice_rate = _resolve_character_voice(shot, project, default_voice)
            mp3_path = work_dir / f"{shot.id}_vo.mp3"
            ok = await _synthesize_edge_tts_line(spoken, voice_id, voice_rate, mp3_path)
            if ok:
                vo = _extract_audio_to_pcm(mp3_path)

        # Optionally auto-extend shot duration so dialogue never cuts mid-sentence
        if vo is not None and settings.auto_fit_dialogue:
            min_needed = (len(vo) / SAMPLE_RATE) + 1.15
            if min_needed > shot.duration_sec:
                shot.duration_sec = round(min(20.0, min_needed), 2)

        target_n = int(max(1.0, shot.duration_sec) * SAMPLE_RATE)
        bed = (
            _synth_shot_bed(shot, rng, shot.duration_sec) * 0.72
            if settings.audio_mode == "voiceover_and_ambience"
            else np.zeros(target_n, dtype=np.float32)
        )
        if len(bed) != target_n:
            bed = np.pad(bed, (0, max(0, target_n - len(bed))))[:target_n]

        # Mix native audio from animated MP4 clip (e.g. Veo / Kling / Muse upload) if present
        if shot.asset_kind == "video" and shot.asset_path and Path(shot.asset_path).exists():
            native = _extract_audio_to_pcm(Path(shot.asset_path))
            if native is not None and len(native) > 200:
                fit = native[:target_n]
                bed[: len(fit)] += fit * (0.55 if vo is not None else 0.85)

        if vo is not None and len(vo) > 0:
            # Delay voice slightly for natural cinema pacing after hard cut
            start = min(int(0.45 * SAMPLE_RATE), max(0, target_n - 200))
            fit_len = min(len(vo), target_n - start)
            duck = _duck_envelope(target_n, start, start + fit_len, duck_gain=0.28)
            bed *= duck
            # Normalize speech clip slightly so all characters sit at balanced volume
            vpeak = float(np.max(np.abs(vo[:fit_len]))) + 1e-5
            vo_norm = vo[:fit_len] * min(2.2, 0.86 / vpeak)
            bed[start : start + fit_len] += vo_norm

        master_segments.append(bed)

    audio = np.concatenate(master_segments) if master_segments else np.zeros(SAMPLE_RATE, dtype=np.float32)
    audio = np.nan_to_num(audio, nan=0.0, posinf=0.0, neginf=0.0)
    peak = float(np.max(np.abs(audio)))
    if peak > 0.01:
        audio = audio * (0.86 / peak)

    stereo = np.stack([audio, audio], axis=1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return out_wav
