from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from .models import CharacterSheet, RenderSettings, SceneShot, StoryboardProject
from .storyboard import NEGATIVE_PROMPT_BASE, now_iso

BASE_DIR = Path(__file__).resolve().parent.parent
DEMO_ASSETS_DIR = BASE_DIR / "demo_assets"

CRIMSON_SNOW_SCRIPT = """SCENE 1 - Moonlit Arrival
Beneath a silver full moon, Vesper walks alone through a snow-covered cedar forest. Crisp moonlight catches his tailored white coat as fresh snow drifts between the dark pines.

SCENE 2 - Cabin Watch
High on the wooden porch of a mountain cabin, Ren and Hana spot the intruder through the blowing snow. An amber paper lantern glows behind them as Hana points fiercely toward the treeline.

SCENE 3 - The Standoff
Outside in the snowy courtyard, Vesper drops into a low menacing stance. Across from him stands Kuro, calm and unmoving in a long black traveler cloak with crimson cloud embroidery, hand resting on his katana while the others watch silently from the porch.

SCENE 4 - Fiery Clash
Blades collide in a violent storm of snow and sparks. Kuro's eye glints scarlet as orange and crimson fire erupts between them, illuminating flying embers against the dark winter night.

SCENE 5 - Blood Moon Omen
Silence falls over the ridge. A sleek black raven perches on a snow-laden pine branch before an enormous glowing crimson blood moon, one scarlet eye fixed downward through the drifting flakes.

SCENE 6 - Sunrise Farewell
Golden dawn breaks over the snowy peaks. Seen from behind, Kuro walks peacefully down the mountain path into warm morning light while Ren, Hana, and their companions wave goodbye from the cabin porch as a lone raven crosses the sky."""

EXAMPLE_SCRIPTS: List[Dict[str, str]] = [
    {
        "id": "crimson_snow",
        "title": "Crimson Snow (Winter Showdown)",
        "style_preset": "winter_cel_anime",
        "script": CRIMSON_SNOW_SCRIPT,
    },
    {
        "id": "rooftop_rain",
        "title": "Midnight Rain (Rooftop Duel)",
        "style_preset": "neon_rain",
        "script": """SCENE 1 - Neon Skyline
Heavy rain hammers a dark Tokyo rooftop overlooking amber city reflections. Akira stands alone at the parapet beneath a flickering lantern sign.

SCENE 2 - Shadow Entry
Across the wet concrete, Kage steps from the mist holding a silver umbrella. Thunder rolls across the storm-indigo sky.

SCENE 3 - Blade In The Rain
Both dash forward through curtains of falling rain. Steel clashes in a blinding flash of sparks as puddles explode around their boots.

SCENE 4 - Dawn Break
As the storm clouds split, soft golden morning light spills across the drying rooftop. Akira sheathes his blade and looks calmly over the waking city.""",
    },
    {
        "id": "sakura_promise",
        "title": "Last Petal (Twilight Farewell)",
        "style_preset": "sakura_dawn",
        "script": """SCENE 1 - Shrine Steps
At twilight, drifting cherry blossom petals sweep across the stone steps of an old hillside shrine. Mei waits beside the warm stone lantern.

SCENE 2 - Quiet Reunion
Haru arrives breathless at the base of the stairs, carrying his travel pack. Soft dusk amber clouds glow behind the distant mountains.

SCENE 3 - Shared Promise
Mei: "Promise you will return before winter ends."
Haru smiles gently and hands her a folded wooden charm as petals swirl around them.

SCENE 4 - Horizon Departure
Dawn light turns the blossoms gold. Seen from behind, Haru walks down the sunlit cedar road while Mei waves softly from the shrine gate.""",
    },
]


def build_demo_project() -> StoryboardProject:
    ts = now_iso()
    characters = [
        CharacterSheet(
            id="char_kuro",
            name="Kuro",
            role="protagonist",
            visual_anchor="stoic dark-haired swordsman in a long black traveler cloak with subtle crimson cloud embroidery",
            palette="#e11d48",
            signature_prop="katana",
        ),
        CharacterSheet(
            id="char_vesper",
            name="Vesper",
            role="antagonist",
            visual_anchor="pale-skinned antagonist in a crisp tailored white winter coat and white fedora with dark silver clasp",
            palette="#cbd5e1",
            signature_prop="silver thorn clasp",
        ),
        CharacterSheet(
            id="char_ren",
            name="Ren",
            role="supporting",
            visual_anchor="spiky amber-haired young guardian in a warm rust-orange winter jacket",
            palette="#f97316",
            signature_prop="winter pack",
        ),
        CharacterSheet(
            id="char_hana",
            name="Hana",
            role="supporting",
            visual_anchor="determined dark-haired young woman in a rose-patterned kimono haori and thick woven scarf",
            palette="#fb7185",
            signature_prop="amber lantern",
        ),
    ]

    specs = [
        (
            "shot_01", "Moonlit Arrival", "Vesper walks alone through snow-covered pines beneath a silver full moon.",
            ["Vesper"], "wide_establishing", 5.5, "slow_zoom_in", "midnight_blue", "snow", "hard_cut", "wind_soft",
            "scene_01_moonlit.jpg",
            "Vertical 9:16 high-budget 2D cel-shaded Japanese anime film frame. A pale antagonist in a crisp tailored white winter coat and fedora walking alone through a snowy cedar pine forest beneath a huge silver-blue full moon. Deep midnight blue palette, crisp snowflakes, zero text.",
        ),
        (
            "shot_02", "Cabin Watch", "Ren and Hana spot the intruder from the warm lantern-lit cabin porch.",
            ["Ren", "Hana"], "medium_two_shot", 5.0, "pan_right", "lantern_warm", "snow", "hard_cut", "cabin_warm",
            "scene_02_porch.jpg",
            "Vertical 9:16 high-budget 2D cel-shaded Japanese anime film frame. Two young protectors leaning alertly on a snow-dusted wooden mountain cabin porch railing at night, pointing toward the woods under a glowing amber paper lantern. Zero text.",
        ),
        (
            "shot_03", "The Standoff", "Vesper crouches across from Kuro in the snowy courtyard while friends watch from the porch.",
            ["Vesper", "Kuro"], "wide_confrontation", 5.5, "pan_left", "midnight_blue", "snow", "hard_cut", "wind_soft",
            "scene_03_standoff.jpg",
            "Vertical 9:16 wide cinematic anime confrontation shot in a snowy courtyard outside a warm-lit wooden cabin. White-coated antagonist crouches left, stoic black-cloaked swordsman stands right, onlookers on elevated porch behind them. Zero text.",
        ),
        (
            "shot_04", "Fiery Clash", "Kuro and Vesper collide in an explosion of katana sparks, crimson fire, and swirling snow.",
            ["Kuro", "Vesper"], "action_clash", 4.5, "impact_shake", "crimson_clash", "embers", "flash_crimson", "clash_impact",
            "scene_04_clash.jpg",
            "Vertical 9:16 dynamic high-energy 2D anime action shot. Stoic black-cloaked warrior with scarlet eye glint clashes blades with white-coated opponent in swirling snow illuminated by fiery orange-crimson bursts and embers. Zero text.",
        ),
        (
            "shot_05", "Blood Moon Omen", "A black raven with a glowing scarlet eye perches before an enormous crimson blood moon.",
            [], "symbolic_closeup", 5.5, "slow_zoom_in", "blood_moon", "snow", "hard_cut", "ominous_pulse",
            "scene_05_crow.jpg",
            "Vertical 9:16 haunting symbolic anime close-up. Sleek black raven perched on a snow-laden pine branch with one glowing scarlet eye against an enormous crimson blood moon in a stormy midnight sky. Zero text.",
        ),
        (
            "shot_06", "Sunrise Farewell", "At golden dawn, Kuro walks down the snowy path while the companions wave goodbye from the porch.",
            ["Kuro", "Ren", "Hana"], "rear_tracking_farewell", 7.0, "slow_zoom_out", "golden_dawn", "dust_motes", "crossfade", "sunrise_swell",
            "scene_06_sunrise.jpg",
            "Vertical 9:16 emotional golden-hour sunrise anime ending shot. Lone black-cloaked warrior walks away down a snowy mountain path toward radiant sunrise peaks while young companions wave warmly from the wooden cabin porch. Zero text.",
        ),
    ]

    shots: List[SceneShot] = []
    for idx, (sid, title, beat, chars, st, dur, cam, mood, part, trans, sfx, fname, prompt) in enumerate(specs):
        fpath = DEMO_ASSETS_DIR / fname
        exists = fpath.exists()
        shots.append(
            SceneShot(
                id=sid,
                index=idx,
                title=title,
                beat_summary=beat,
                narration=beat,
                characters=chars,
                shot_type=st,  # type: ignore[arg-type]
                duration_sec=dur,
                camera_move=cam,  # type: ignore[arg-type]
                lighting_mood=mood,  # type: ignore[arg-type]
                particles=part,  # type: ignore[arg-type]
                transition_in=trans,  # type: ignore[arg-type]
                sfx_cue=sfx,
                image_prompt=prompt,
                video_prompt=f"{prompt} Smooth 24fps anime motion, camera move: {cam.replace('_', ' ')}.",
                negative_prompt=NEGATIVE_PROMPT_BASE,
                asset_path=str(fpath) if exists else None,
                asset_url=f"/demo_assets/{fname}" if exists else None,
                asset_kind="image" if exists else "none",
            )
        )

    return StoryboardProject(
        id="demo_crimson_snow",
        title="Crimson Snow",
        script_text=CRIMSON_SNOW_SCRIPT,
        style_preset="winter_cel_anime",
        arc_summary=(
            "6 vertical 9:16 anime keyframes · 33.0s sample arc · Midnight blue arrival → "
            "amber lantern watch → crimson clash → blood moon omen → golden sunrise farewell"
        ),
        characters=characters,
        shots=shots,
        settings=RenderSettings(
            aspect_ratio="9:16",
            resolution="720p",
            fps=24,
            audio_mode="cinematic_ambience",
            captions_enabled=False,
            style_preset="winter_cel_anime",
            visual_provider="demo_or_upload",
        ),
        created_at=ts,
        updated_at=ts,
    )
