from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

AspectRatio = Literal["9:16", "16:9", "1:1"]
VisualProvider = Literal[
    "demo_or_upload",
    "local_atmospheric",
    "gemini_imagen",
    "openai_image",
    "replicate",
    "fal",
    "comfyui",
]
VideoProvider = Literal[
    "gemini_veo",
    "fal_video",
    "replicate_video",
]
AudioMode = Literal["cinematic_ambience", "voiceover_and_ambience", "voiceover_only", "silent"]
TransitionType = Literal["hard_cut", "crossfade", "flash_white", "flash_crimson"]
CameraMove = Literal[
    "slow_zoom_in",
    "slow_zoom_out",
    "pan_left",
    "pan_right",
    "tilt_up",
    "tilt_down",
    "impact_shake",
    "static_breath",
]
ParticleEffect = Literal["snow", "embers", "rain", "petals", "dust_motes", "none"]
LightingMood = Literal[
    "midnight_blue",
    "lantern_warm",
    "storm_indigo",
    "crimson_clash",
    "blood_moon",
    "golden_dawn",
    "dusk_amber",
    "neon_rain",
]
ShotType = Literal[
    "wide_establishing",
    "medium_two_shot",
    "wide_confrontation",
    "action_clash",
    "reaction_closeup",
    "symbolic_closeup",
    "rear_tracking_farewell",
]

VOICE_CATALOG: List[Dict[str, str]] = [
    {"id": "en-US-AndrewNeural", "label": "Andrew — Calm Hero (Male)"},
    {"id": "en-GB-RyanNeural", "label": "Ryan — Cold Villain (UK Male)"},
    {"id": "en-US-ChristopherNeural", "label": "Christopher — Deep Warrior (Male)"},
    {"id": "en-US-EricNeural", "label": "Eric — Energetic Youth (Male)"},
    {"id": "en-US-AvaNeural", "label": "Ava — Determined Heroine (Female)"},
    {"id": "en-US-AriaNeural", "label": "Aria — Expressive Lead (Female)"},
    {"id": "en-GB-SoniaNeural", "label": "Sonia — Noble/Mysterious (UK Female)"},
    {"id": "en-US-GuyNeural", "label": "Guy — Dramatic Narrator (Male)"},
]

SFX_CATALOG: List[Dict[str, str]] = [
    {"id": "wind_soft", "label": "Winter Wind"},
    {"id": "footsteps_snow", "label": "Snow Footsteps"},
    {"id": "cabin_warm", "label": "Warm Hearth / Lantern"},
    {"id": "sword_clash", "label": "Katana Clash + Sparks"},
    {"id": "fire_burst", "label": "Fire Burst + Embers"},
    {"id": "crow_caw", "label": "Raven Caw + Pulse"},
    {"id": "ominous_pulse", "label": "Blood Moon Heartbeat"},
    {"id": "thunder_rain", "label": "Rain + Thunder"},
    {"id": "gentle_chime", "label": "Soft Chime"},
    {"id": "sunrise_swell", "label": "Sunrise Chord Swell"},
]


class CharacterSheet(BaseModel):
    id: str
    name: str
    role: str = "supporting"
    visual_anchor: str = Field(
        description="Locked visual description appended to every image/video prompt for character consistency."
    )
    palette: str = "#cbd5e1"
    signature_prop: str = ""
    voice_id: str = "en-US-AndrewNeural"
    voice_rate: str = "+0%"


class SceneShot(BaseModel):
    id: str
    index: int
    title: str
    beat_summary: str
    narration: str = ""
    dialogue: str = ""
    speaker: str = ""
    characters: List[str] = Field(default_factory=list)
    shot_type: ShotType = "wide_establishing"
    duration_sec: float = Field(default=5.0, ge=1.5, le=20.0)
    camera_move: CameraMove = "slow_zoom_in"
    lighting_mood: LightingMood = "midnight_blue"
    particles: ParticleEffect = "snow"
    transition_in: TransitionType = "hard_cut"
    sfx_cue: str = "wind_soft"
    image_prompt: str = ""
    motion_prompt: str = ""
    video_prompt: str = ""
    negative_prompt: str = (
        "text, subtitles, captions, watermark, logo, split screen, UI overlay, "
        "blurry anatomy, extra limbs, low detail, 3D plastic render"
    )
    asset_path: Optional[str] = None
    asset_url: Optional[str] = None
    asset_kind: Literal["image", "video", "generated_local", "none"] = "none"


class StylePreset(BaseModel):
    id: str
    name: str
    description: str
    prompt_suffix: str
    default_lighting: LightingMood
    default_particles: ParticleEffect


class RenderSettings(BaseModel):
    aspect_ratio: AspectRatio = "9:16"
    resolution: Literal["720p", "1080p"] = "720p"
    fps: int = Field(default=24, ge=12, le=30)
    audio_mode: AudioMode = "voiceover_and_ambience"
    voice_name: str = "en-US-GuyNeural"
    auto_fit_dialogue: bool = True
    captions_enabled: bool = False
    style_preset: str = "winter_cel_anime"
    visual_provider: VisualProvider = "demo_or_upload"
    video_provider: VideoProvider = "fal_video"
    default_transition: TransitionType = "hard_cut"


class StoryboardProject(BaseModel):
    id: str
    title: str
    script_text: str
    style_preset: str = "winter_cel_anime"
    arc_summary: str = ""
    characters: List[CharacterSheet] = Field(default_factory=list)
    shots: List[SceneShot] = Field(default_factory=list)
    settings: RenderSettings = Field(default_factory=RenderSettings)
    created_at: str = ""
    updated_at: str = ""
    last_render_url: Optional[str] = None
    last_render_path: Optional[str] = None
    last_render_duration: Optional[float] = None


class ParseScriptRequest(BaseModel):
    title: str = "Untitled Anime Story"
    script_text: str
    style_preset: str = "winter_cel_anime"
    target_duration_sec: Optional[float] = None
    use_llm: bool = False


class GenerateAssetsRequest(BaseModel):
    provider: VisualProvider = "local_atmospheric"
    shot_ids: Optional[List[str]] = None
    overwrite: bool = False


class AnimateShotsRequest(BaseModel):
    provider: VideoProvider = "fal_video"
    shot_ids: Optional[List[str]] = None
    overwrite: bool = False


class RenderVideoRequest(BaseModel):
    settings: Optional[RenderSettings] = None


class ProviderStatus(BaseModel):
    id: str
    name: str
    mode: str
    kind: Literal["image", "video", "tts"] = "image"
    configured: bool
    detail: str
    env_var: str = ""


class SystemCapabilities(BaseModel):
    ffmpeg_available: bool
    llm_available: bool
    llm_provider: Optional[str] = None
    edge_tts_available: bool
    providers: List[ProviderStatus] = Field(default_factory=list)
    style_presets: List[StylePreset] = Field(default_factory=list)
    voices: List[Dict[str, str]] = Field(default_factory=list)
    sfx_cues: List[Dict[str, str]] = Field(default_factory=list)
    examples: List[Dict[str, str]] = Field(default_factory=list)
