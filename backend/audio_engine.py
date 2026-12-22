from __future__ import annotations

import math
import os
import subprocess
import wave
from pathlib import Path
from typing import List, Optional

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


def _smooth_env(n: int, fade_in_s: float = 0.45, fade_out_s: float = 0.55) -> np.ndarray:
    env = np.ones(n, dtype=np.float32)
    fi = min(int(fade_in_s * SAMPLE_RATE), n // 2)
    fo = min(int(fade_out_s * SAMPLE_RATE), n // 2)
    if fi > 1:
        env[:fi] = np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 1:
        env[-fo:] = np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return env


def _synth_shot_bed(shot: SceneShot, rng: np.random.Generator) -> np.ndarray:
    n = int(max(1.0, shot.duration_sec) * SAMPLE_RATE)
    t = np.linspace(0.0, shot.duration_sec, n, endpoint=False, dtype=np.float32)
    buf = np.zeros(n, dtype=np.float32)

    mood = shot.lighting_mood
    cue = shot.sfx_cue

    # Subtle ambient wind / room tone matched to mood
    if mood in ("midnight_blue", "storm_indigo", "blood_moon"):
        wind = _soft_noise(n, rng, alpha=0.018)
        mod = 0.6 + 0.4 * np.sin(2 * math.pi * 0.22 * t)
        buf += wind * mod * 0.14
        # Low cinematic string/pad drone (D2 + A2)
        drone = 0.07 * np.sin(2 * math.pi * 73.42 * t) + 0.045 * np.sin(2 * math.pi * 110.0 * t)
        buf += drone * (0.75 + 0.25 * np.sin(2 * math.pi * 0.14 * t))
    elif mood == "lantern_warm":
        wind = _soft_noise(n, rng, alpha=0.012) * 0.07
        # Warm soft fifth chord (G2 + D3 + B3)
        pad = (
            0.06 * np.sin(2 * math.pi * 98.0 * t)
            + 0.04 * np.sin(2 * math.pi * 146.83 * t)
            + 0.025 * np.sin(2 * math.pi * 246.94 * t)
        )
        buf += wind + pad
    elif mood == "crimson_clash":
        # Tense wind + sub-bass pulse + metallic impact hit at start & mid-beat
        wind = _soft_noise(n, rng, alpha=0.06) * 0.12
        pulse = 0.11 * np.sin(2 * math.pi * 55.0 * t) * (0.65 + 0.35 * np.sin(2 * math.pi * 2.1 * t))
        buf += wind + pulse
        for hit_frac in (0.04, 0.42):
            hit_idx = int(hit_frac * n)
            hit_len = min(int(1.2 * SAMPLE_RATE), n - hit_idx)
            if hit_len > 100:
                ht = np.linspace(0.0, hit_len / SAMPLE_RATE, hit_len, dtype=np.float32)
                freq = 120.0 * np.exp(-ht * 4.5) + 36.0
                boom = np.sin(2 * math.pi * np.cumsum(freq) / SAMPLE_RATE) * np.exp(-ht * 3.8)
                spark = _soft_noise(hit_len, rng, alpha=0.25) * np.exp(-ht * 9.0) * 0.45
                buf[hit_idx : hit_idx + hit_len] += (boom * 0.38 + spark)
    elif mood == "neon_rain":
        rain = _soft_noise(n, rng, alpha=0.14) * 0.11
        drone = 0.055 * np.sin(2 * math.pi * 82.41 * t) + 0.035 * np.sin(2 * math.pi * 123.47 * t)
        buf += rain + drone
    elif mood in ("golden_dawn", "dusk_amber"):
        # Radiant major sunrise swell (D3 + A3 + F#4 + A4)
        swell = np.clip(t / max(1.0, shot.duration_sec * 0.55), 0.18, 1.0)
        chord = (
            0.065 * np.sin(2 * math.pi * 146.83 * t)
            + 0.050 * np.sin(2 * math.pi * 220.0 * t)
            + 0.035 * np.sin(2 * math.pi * 369.99 * t)
            + 0.022 * np.sin(2 * math.pi * 440.0 * t)
        )
        breeze = _soft_noise(n, rng, alpha=0.015) * 0.045
        buf += (chord * swell) + breeze
    else:
        buf += _soft_noise(n, rng, alpha=0.02) * 0.08

    if cue == "ominous_pulse":
        # Deep heartbeat pulse under the blood moon
        heartbeat = np.exp(-((t % 1.35) * 14.0)) * np.sin(2 * math.pi * 52.0 * t) * 0.24
        buf += heartbeat

    if cue == "gentle_chime" or mood == "golden_dawn":
        chime_t = np.clip(t - 0.35, 0.0, None)
        mask = (t >= 0.35).astype(np.float32)
        chime = np.sin(2 * math.pi * 880.0 * chime_t) * np.exp(-chime_t * 2.1) * 0.04 * mask
        buf += chime

    return buf * _smooth_env(n, fade_in_s=0.25, fade_out_s=0.35)


def generate_cinematic_ambience(project: StoryboardProject, out_wav: Path) -> Path:
    rng = np.random.default_rng(42)
    segments = [_synth_shot_bed(shot, rng) for shot in project.shots]
    if not segments:
        segments = [np.zeros(SAMPLE_RATE * 2, dtype=np.float32)]

    audio = np.concatenate(segments)
    peak = float(np.max(np.abs(audio)))
    if peak > 0.01:
        audio = audio * (0.72 / peak)

    stereo = np.stack([audio, audio], axis=1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return out_wav


async def _synthesize_edge_tts_line(text: str, voice: str, out_mp3: Path) -> bool:
    try:
        import edge_tts

        communicate = edge_tts.Communicate(text=text, voice=voice)
        await communicate.save(str(out_mp3))
        return out_mp3.exists() and out_mp3.stat().st_size > 200
    except Exception:
        return False


def _mp3_to_pcm_array(mp3_path: Path) -> Optional[np.ndarray]:
    wav_tmp = mp3_path.with_suffix(".tmp.wav")
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(mp3_path),
                "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "wav", str(wav_tmp),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        with wave.open(str(wav_tmp), "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            arr = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
        wav_tmp.unlink(missing_ok=True)
        return arr
    except Exception:
        wav_tmp.unlink(missing_ok=True)
        return None


async def build_project_audio(
    project: StoryboardProject,
    settings: RenderSettings,
    work_dir: Path,
) -> Optional[Path]:
    if settings.audio_mode == "silent":
        return None

    out_wav = work_dir / "master_audio.wav"
    if settings.audio_mode == "cinematic_ambience":
        return generate_cinematic_ambience(project, out_wav)

    # Voiceover modes (mixed with ambience if requested)
    rng = np.random.default_rng(42)
    master_segments: List[np.ndarray] = []
    voice_name = settings.voice_name or os.getenv("TTS_VOICE", "en-US-AndrewNeural")

    for shot in project.shots:
        target_n = int(max(1.0, shot.duration_sec) * SAMPLE_RATE)
        bed = (
            _synth_shot_bed(shot, rng) * 0.42
            if settings.audio_mode == "voiceover_and_ambience"
            else np.zeros(target_n, dtype=np.float32)
        )
        if len(bed) != target_n:
            bed = np.pad(bed, (0, max(0, target_n - len(bed))))[:target_n]

        spoken = (shot.dialogue or shot.narration or "").strip()
        if spoken:
            mp3_path = work_dir / f"{shot.id}_vo.mp3"
            ok = await _synthesize_edge_tts_line(spoken, voice_name, mp3_path)
            if ok:
                vo = _mp3_to_pcm_array(mp3_path)
                if vo is not None and len(vo) > 0:
                    start = min(int(0.25 * SAMPLE_RATE), max(0, target_n - 100))
                    fit_len = min(len(vo), target_n - start)
                    bed[start : start + fit_len] += vo[:fit_len] * 0.92
        master_segments.append(bed)

    audio = np.concatenate(master_segments) if master_segments else np.zeros(SAMPLE_RATE, dtype=np.float32)
    peak = float(np.max(np.abs(audio)))
    if peak > 0.01:
        audio = audio * (0.85 / peak)

    stereo = np.stack([audio, audio], axis=1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return out_wav
