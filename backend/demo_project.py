from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from .models import CharacterSheet, RenderSettings, SceneShot, StoryboardProject
from .storyboard import NEGATIVE_PROMPT_BASE, now_iso

BASE_DIR = Path(__file__).resolve().parent.parent
DEMO_ASSETS_DIR = BASE_DIR / "demo_assets"

CRIMSON_SNOW_SCRIPT = """SCENE 1 - Moonlit Arrival
Beneath a silver full moon, Vesper walks alone through a snow-covered cedar forest. Crisp moonlight catches his tailored white coat as fresh snow drifts between the dark pines.
Vesper: "You cannot hide beneath the winter moon forever."

SCENE 2 - Cabin Watch
High on the wooden porch of a mountain cabin, Ren and Hana spot the intruder through the blowing snow. An amber paper lantern glows behind them as Hana points fiercely toward the treeline.
Hana: "Ren, look! Someone's coming through the pines!"

SCENE 3 - The Standoff
Outside in the snowy courtyard, Vesper drops into a low menacing stance. Across from him stands Kuro, calm and unmoving in a long black traveler cloak with crimson cloud embroidery, hand resting on his katana.
Kuro: "Take one more step, and this snow turns red."

SCENE 4 - Fiery Clash
Blades collide in a violent storm of snow and sparks. Kuro's eye glints scarlet as orange and crimson fire erupts between them, illuminating flying embers against the dark winter night.
Vesper: "Show me your steel!"

SCENE 5 - Blood Moon Omen
Silence falls over the ridge. A sleek black raven perches on a snow-laden pine branch before an enormous glowing crimson blood moon, one scarlet eye fixed downward through the drifting flakes.
Kuro: "You're already trapped beneath the crimson moon."

SCENE 6 - Sunrise Farewell
Golden dawn breaks over the snowy peaks. Seen from behind, Kuro walks peacefully down the mountain path into warm morning light while Ren, Hana, and their companions wave goodbye from the cabin porch.
Ren: "Thank you, Kuro! We won't forget you!" """.strip()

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
Akira: "You tracked me all the way up here."

SCENE 2 - Shadow Entry
Across the wet concrete, Kage steps from the mist holding a silver umbrella. Thunder rolls across the storm-indigo sky.
Kage: "Hand over the seal, and tonight ends quietly."

SCENE 3 - Blade In The Rain
Both dash forward through curtains of falling rain. Steel clashes in a blinding flash of sparks as puddles explode around their boots.
Akira: "Not a chance!"

SCENE 4 - Dawn Break
As the storm clouds split, soft golden morning light spills across the drying rooftop. Akira sheathes his blade and looks calmly over the waking city.
Akira: "The storm is over." """,
    },
    {
        "id": "sakura_promise",
        "title": "Last Petal (Twilight Farewell)",
        "style_preset": "sakura_dawn",
        "script": """SCENE 1 - Shrine Steps
At twilight, drifting cherry blossom petals sweep across the stone steps of an old hillside shrine. Mei waits beside the warm stone lantern.
Mei: "I knew you'd come before the last blossom fell."

SCENE 2 - Quiet Reunion
Haru arrives breathless at the base of the stairs, carrying his travel pack. Soft dusk amber clouds glow behind the distant mountains.
Haru: "Sorry I kept you waiting so long."

SCENE 3 - Shared Promise
Mei smiles gently as petals swirl around them.
Mei: "Promise you will return before winter ends."

SCENE 4 - Horizon Departure
Dawn light turns the blossoms gold. Seen from behind, Haru walks down the sunlit cedar road while Mei waves softly from the shrine gate.
Haru: "I promise. Wait for me." """,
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
            voice_id="en-US-AndrewNeural",
            voice_rate="-6%",
        ),
        CharacterSheet(
            id="char_vesper",
            name="Vesper",
            role="antagonist",
            visual_anchor="pale-skinned antagonist in a crisp tailored white winter coat and white fedora with dark silver clasp",
            palette="#cbd5e1",
            signature_prop="silver thorn clasp",
            voice_id="en-GB-RyanNeural",
            voice_rate="-4%",
        ),
        CharacterSheet(
            id="char_ren",
            name="Ren",
            role="supporting",
            visual_anchor="spiky amber-haired young guardian in a warm rust-orange winter jacket",
            palette="#f97316",
            signature_prop="winter pack",
            voice_id="en-US-EricNeural",
            voice_rate="+4%",
        ),
        CharacterSheet(
            id="char_hana",
            name="Hana",
            role="supporting",
            visual_anchor="determined dark-haired young woman in a rose-patterned kimono haori and thick woven scarf",
            palette="#fb7185",
            signature_prop="amber lantern",
            voice_id="en-US-AvaNeural",
            voice_rate="+2%",
        ),
    ]

    specs = [
        (
            "shot_01", "Moonlit Arrival",
            "Vesper walks slowly through snow-covered pines beneath a silver full moon.",
            "Vesper", "You cannot hide beneath the winter moon forever.",
            ["Vesper"], "wide_establishing", 5.5, "slow_zoom_in", "midnight_blue", "snow", "hard_cut", "footsteps_snow",
            "scene_01_moonlit.jpg",
            "Vertical 9:16 high-budget 2D cel-shaded Japanese anime film frame. Pale antagonist in crisp tailored white winter coat and fedora walking through snowy cedar pine forest beneath a huge silver-blue full moon. Zero text.",
            "Vesper walks steadily toward the camera down the snowy trail, white coat fluttering softly in the icy wind, cold breath misting in the moonlight, drifting snowflakes across the frame, smooth 24fps anime animation.",
        ),
        (
            "shot_02", "Cabin Watch",
            "Ren and Hana spot the intruder from the warm lantern-lit cabin porch.",
            "Hana", "Ren, look! Someone's coming through the pines!",
            ["Ren", "Hana"], "medium_two_shot", 5.0, "pan_right", "lantern_warm", "snow", "hard_cut", "wind_soft",
            "scene_02_porch.jpg",
            "Vertical 9:16 high-budget 2D cel-shaded Japanese anime film frame. Two young protectors leaning alertly on a snow-dusted wooden mountain cabin porch railing at night under a glowing amber paper lantern. Zero text.",
            "Hana urgently points toward the dark forest and turns her head toward Ren speaking anxiously, Ren grips the wooden railing leaning forward, amber lantern sways gently in the snowy breeze, scarves fluttering, 24fps anime.",
        ),
        (
            "shot_03", "The Standoff",
            "Vesper crouches across from Kuro in the snowy courtyard while friends watch from the porch.",
            "Kuro", "Take one more step, and this snow turns red.",
            ["Vesper", "Kuro"], "wide_confrontation", 5.5, "pan_left", "midnight_blue", "snow", "hard_cut", "wind_soft",
            "scene_03_standoff.jpg",
            "Vertical 9:16 wide cinematic anime confrontation shot in a snowy courtyard outside a warm-lit wooden cabin. White-coated antagonist crouches left, stoic black-cloaked swordsman stands right. Zero text.",
            "Kuro's black cloak billows powerfully in the wind as his thumb slowly pushes the katana tsuba open; Vesper shifts lower into a predatory crouch breathing cold vapor; onlookers watch tensely from the warm porch, 24fps anime.",
        ),
        (
            "shot_04", "Fiery Clash",
            "Kuro and Vesper collide in an explosion of katana sparks, crimson fire, and swirling snow.",
            "Vesper", "Show me your steel!",
            ["Kuro", "Vesper"], "action_clash", 4.5, "impact_shake", "crimson_clash", "embers", "flash_crimson", "sword_clash",
            "scene_04_clash.jpg",
            "Vertical 9:16 dynamic high-energy 2D anime action shot. Stoic black-cloaked warrior with scarlet eye glint clashes blades with white-coated opponent in swirling snow illuminated by fiery orange-crimson bursts. Zero text.",
            "Intense high-speed anime blade lock: sparks and fiery crimson flames surge outward as both fighters strain and push apart, cloaks whipping violently, glowing scarlet eye flare, swirling embers and snow streaks, 24fps anime.",
        ),
        (
            "shot_05", "Blood Moon Omen",
            "A black raven with a glowing scarlet eye perches before an enormous crimson blood moon.",
            "Kuro", "You're already trapped beneath the crimson moon.",
            ["Kuro"], "symbolic_closeup", 5.5, "slow_zoom_in", "blood_moon", "snow", "hard_cut", "crow_caw",
            "scene_05_crow.jpg",
            "Vertical 9:16 haunting symbolic anime close-up. Sleek black raven perched on a snow-laden pine branch with one glowing scarlet eye against an enormous crimson blood moon. Zero text.",
            "The black raven tilts its head slowly as feathers ruffle in the gale and its scarlet eye pulses with crimson light; clouds drift silently across the giant glowing blood moon while snow falls softly, 24fps anime.",
        ),
        (
            "shot_06", "Sunrise Farewell",
            "At golden dawn, Kuro walks down the snowy path while the companions wave goodbye from the porch.",
            "Ren", "Thank you, Kuro! We won't forget you!",
            ["Kuro", "Ren", "Hana"], "rear_tracking_farewell", 7.0, "slow_zoom_out", "golden_dawn", "dust_motes", "crossfade", "sunrise_swell",
            "scene_06_sunrise.jpg",
            "Vertical 9:16 emotional golden-hour sunrise anime ending shot. Lone black-cloaked warrior walks away down a snowy mountain path toward radiant sunrise peaks while companions wave warmly from the wooden cabin porch. Zero text.",
            "Kuro walks peacefully away down the sunlit snowy road, black cloak swaying softly in the golden morning breeze; the four friends on the wooden cabin porch wave energetically and smile warmly as a distant raven glides across the sunrise sky, 24fps anime.",
        ),
    ]

    shots: List[SceneShot] = []
    for idx, (sid, title, beat, speaker, dialogue, chars, st, dur, cam, mood, part, trans, sfx, fname, prompt, motion) in enumerate(specs):
        fpath = DEMO_ASSETS_DIR / fname
        exists = fpath.exists()
        shots.append(
            SceneShot(
                id=sid,
                index=idx,
                title=title,
                beat_summary=beat,
                narration="",
                speaker=speaker,
                dialogue=dialogue,
                characters=chars,
                shot_type=st,  # type: ignore[arg-type]
                duration_sec=dur,
                camera_move=cam,  # type: ignore[arg-type]
                lighting_mood=mood,  # type: ignore[arg-type]
                particles=part,  # type: ignore[arg-type]
                transition_in=trans,  # type: ignore[arg-type]
                sfx_cue=sfx,
                image_prompt=prompt,
                motion_prompt=motion,
                video_prompt=f"{prompt} Motion: {motion}",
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
            "6 voiced 9:16 anime shots · Multi-character dialogue + SFX · "
            "Midnight blue arrival → lantern watch → katana clash → blood moon raven → golden sunrise farewell"
        ),
        characters=characters,
        shots=shots,
        settings=RenderSettings(
            aspect_ratio="9:16",
            resolution="720p",
            fps=24,
            audio_mode="voiceover_and_ambience",
            auto_fit_dialogue=True,
            captions_enabled=False,
            style_preset="winter_cel_anime",
            visual_provider="demo_or_upload",
            video_provider="fal_video",
        ),
        created_at=ts,
        updated_at=ts,
    )
