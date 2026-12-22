from __future__ import annotations

import asyncio
import importlib.util
import os
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .demo_project import EXAMPLE_SCRIPTS, build_demo_project
from .models import (
    SFX_CATALOG,
    VOICE_CATALOG,
    AnimateShotsRequest,
    GenerateAssetsRequest,
    ParseScriptRequest,
    RenderVideoRequest,
    StoryboardProject,
    SystemCapabilities,
)
from .providers import animate_shot_to_video, generate_shot_asset, get_provider_statuses
from .storage import (
    BASE_DIR,
    DEMO_ASSETS_DIR,
    OUTPUTS_DIR,
    UPLOADS_DIR,
    delete_project,
    ensure_demo_project,
    list_projects,
    load_project,
    save_project,
)
from .storyboard import STYLE_PRESETS, parse_script_local, parse_script_with_llm
from .video_renderer import render_project_video

load_dotenv(BASE_DIR / ".env")

STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Anime Video Studio", version="2.0.0")

# Track async render jobs in memory
RENDER_JOBS: Dict[str, Dict[str, Any]] = {}

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/demo_assets", StaticFiles(directory=str(DEMO_ASSETS_DIR)), name="demo_assets")
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")
app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")


@app.on_event("startup")
async def _startup() -> None:
    ensure_demo_project()


@app.get("/")
async def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/capabilities", response_model=SystemCapabilities)
async def get_capabilities() -> SystemCapabilities:
    gemini = bool(os.getenv("GEMINI_API_KEY", "").strip())
    openai = bool(os.getenv("OPENAI_API_KEY", "").strip())
    return SystemCapabilities(
        ffmpeg_available=shutil.which("ffmpeg") is not None,
        llm_available=gemini or openai,
        llm_provider="Gemini" if gemini else ("OpenAI" if openai else None),
        edge_tts_available=importlib.util.find_spec("edge_tts") is not None,
        providers=get_provider_statuses(),
        style_presets=list(STYLE_PRESETS.values()),
        voices=VOICE_CATALOG,
        sfx_cues=SFX_CATALOG,
        examples=EXAMPLE_SCRIPTS,
    )


@app.post("/api/voices/preview")
async def api_preview_voice(payload: Dict[str, str]):
    import hashlib
    import edge_tts

    voice_id = (payload.get("voice_id") or "en-US-AndrewNeural").strip()
    rate = (payload.get("rate") or "+0%").strip()
    text = (payload.get("text") or "Stand back. The night has only just begun.").strip()[:220]
    cache_dir = OUTPUTS_DIR / "_voice_previews"
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{voice_id}|{rate}|{text}".encode("utf-8")).hexdigest()[:12]
    mp3_path = cache_dir / f"{key}.mp3"
    if not mp3_path.exists() or mp3_path.stat().st_size < 200:
        try:
            comm = edge_tts.Communicate(text=text, voice=voice_id, rate=rate)
            await comm.save(str(mp3_path))
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Voice preview failed: {exc}")
    return {"audio_url": f"/outputs/_voice_previews/{mp3_path.name}", "voice_id": voice_id}


@app.get("/api/projects")
async def api_list_projects():
    return [p.model_dump() for p in list_projects()]


@app.get("/api/projects/{project_id}")
async def api_get_project(project_id: str):
    proj = load_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    return proj.model_dump()


@app.delete("/api/projects/{project_id}")
async def api_delete_project(project_id: str):
    if project_id == "demo_crimson_snow":
        raise HTTPException(status_code=400, detail="Cannot delete built-in demo project")
    if not delete_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return {"deleted": True}


@app.post("/api/projects/reset-demo")
async def api_reset_demo():
    proj = save_project(build_demo_project())
    return proj.model_dump()


@app.post("/api/projects/parse")
async def api_parse_script(req: ParseScriptRequest):
    if not req.script_text.strip():
        raise HTTPException(status_code=400, detail="Script text cannot be empty")
    if req.use_llm:
        proj = await parse_script_with_llm(
            title=req.title,
            script_text=req.script_text,
            style_preset=req.style_preset,
            target_duration_sec=req.target_duration_sec,
        )
    else:
        proj = parse_script_local(
            title=req.title,
            script_text=req.script_text,
            style_preset=req.style_preset,
            target_duration_sec=req.target_duration_sec,
        )
    save_project(proj)
    return proj.model_dump()


@app.put("/api/projects/{project_id}")
async def api_update_project(project_id: str, updated: StoryboardProject):
    updated.id = project_id
    save_project(updated)
    return updated.model_dump()


@app.post("/api/projects/{project_id}/generate-assets")
async def api_generate_assets(project_id: str, req: GenerateAssetsRequest):
    proj = load_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    target_ids = set(req.shot_ids) if req.shot_ids else None
    updated_count = 0
    for shot in proj.shots:
        if target_ids is not None and shot.id not in target_ids:
            continue
        if not req.overwrite and shot.asset_path and Path(shot.asset_path).exists():
            continue
        asset_path, kind = await generate_shot_asset(proj, shot, req.provider, UPLOADS_DIR)
        shot.asset_path = str(asset_path)
        shot.asset_url = f"/uploads/{asset_path.name}?v={uuid.uuid4().hex[:6]}"
        shot.asset_kind = kind  # type: ignore[assignment]
        updated_count += 1

    save_project(proj)
    return {"updated_count": updated_count, "project": proj.model_dump()}


@app.post("/api/projects/{project_id}/animate-shots")
async def api_animate_shots(project_id: str, req: AnimateShotsRequest):
    proj = load_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    target_ids = set(req.shot_ids) if req.shot_ids else None
    animated = 0
    errors: list[str] = []
    for shot in proj.shots:
        if target_ids is not None and shot.id not in target_ids:
            continue
        if not req.overwrite and shot.asset_kind == "video" and shot.asset_path and Path(shot.asset_path).exists():
            continue
        vid_path, msg = await animate_shot_to_video(proj, shot, req.provider, UPLOADS_DIR)
        if vid_path and vid_path.exists():
            shot.asset_path = str(vid_path)
            shot.asset_url = f"/uploads/{vid_path.name}?v={uuid.uuid4().hex[:6]}"
            shot.asset_kind = "video"
            animated += 1
        else:
            errors.append(f"{shot.title}: {msg}")

    save_project(proj)
    if animated == 0 and errors:
        raise HTTPException(status_code=400, detail=errors[0])
    return {"animated_count": animated, "errors": errors, "project": proj.model_dump()}


@app.post("/api/projects/{project_id}/shots/{shot_id}/upload")
async def api_upload_shot_asset(project_id: str, shot_id: str, file: UploadFile = File(...)):
    proj = load_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    shot = next((s for s in proj.shots if s.id == shot_id), None)
    if not shot:
        raise HTTPException(status_code=404, detail="Shot not found")

    ext = Path(file.filename or "frame.jpg").suffix.lower() or ".jpg"
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov", ".webm"):
        raise HTTPException(status_code=400, detail="Unsupported file format")

    out_name = f"{project_id}_{shot_id}_{uuid.uuid4().hex[:6]}{ext}"
    out_path = UPLOADS_DIR / out_name
    data = await file.read()
    out_path.write_bytes(data)

    shot.asset_path = str(out_path)
    shot.asset_url = f"/uploads/{out_name}"
    shot.asset_kind = "video" if ext in (".mp4", ".mov", ".webm") else "image"
    save_project(proj)
    return {"shot": shot.model_dump(), "project": proj.model_dump()}


@app.post("/api/projects/{project_id}/render")
async def api_start_render(project_id: str, req: RenderVideoRequest):
    proj = load_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    if shutil.which("ffmpeg") is None:
        raise HTTPException(status_code=500, detail="FFmpeg is not installed on this server")

    settings = req.settings or proj.settings
    proj.settings = settings
    save_project(proj)

    job_id = uuid.uuid4().hex[:10]
    RENDER_JOBS[job_id] = {
        "job_id": job_id,
        "project_id": project_id,
        "status": "queued",
        "progress": 0.0,
        "message": "Queued for rendering...",
        "video_url": None,
        "duration_sec": None,
        "error": None,
    }

    async def _run_job() -> None:
        def _progress(pct: float, msg: str) -> None:
            RENDER_JOBS[job_id]["status"] = "running"
            RENDER_JOBS[job_id]["progress"] = round(pct, 3)
            RENDER_JOBS[job_id]["message"] = msg

        try:
            RENDER_JOBS[job_id]["status"] = "running"
            mp4_path, duration = await render_project_video(proj, settings, OUTPUTS_DIR, progress_cb=_progress)
            video_url = f"/outputs/{mp4_path.name}?v={uuid.uuid4().hex[:6]}"
            proj.last_render_path = str(mp4_path)
            proj.last_render_url = video_url
            proj.last_render_duration = duration
            save_project(proj)
            RENDER_JOBS[job_id].update({
                "status": "completed",
                "progress": 1.0,
                "message": f"Ready — {duration:.1f}s MP4 ({settings.aspect_ratio}, {settings.resolution})",
                "video_url": video_url,
                "duration_sec": duration,
            })
        except Exception as exc:
            RENDER_JOBS[job_id].update({
                "status": "failed",
                "message": str(exc),
                "error": str(exc),
            })

    asyncio.create_task(_run_job())
    return RENDER_JOBS[job_id]


@app.get("/api/jobs/{job_id}")
async def api_get_job(job_id: str):
    job = RENDER_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/api/projects/{project_id}/export-prompts")
async def api_export_prompts(project_id: str):
    proj = load_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    lines = [
        f"# {proj.title} — 9:16 Anime Prompt Pack",
        f"# Arc: {proj.arc_summary}",
        "",
        "## Character Consistency Anchors",
    ]
    for c in proj.characters:
        lines.append(f"- {c.name} ({c.role}): {c.visual_anchor}")
    lines.append("")
    lines.append("## Shot-by-Shot Generation Prompts (Veo / Kling / Runway / Imagen / Muse / Midjourney)")
    for s in proj.shots:
        lines.extend([
            "",
            f"### Shot {s.index + 1:02d}: {s.title} ({s.duration_sec:.1f}s | {s.shot_type} | {s.camera_move} | {s.lighting_mood})",
            f"Beat: {s.beat_summary}",
            f"Image Prompt: {s.image_prompt}",
            f"Video Prompt: {s.video_prompt}",
            f"Negative Prompt: {s.negative_prompt}",
        ])
    return PlainTextResponse("\n".join(lines), media_type="text/markdown")


@app.get("/api/projects/{project_id}/download")
async def api_download_video(project_id: str):
    mp4_path = OUTPUTS_DIR / f"{project_id}.mp4"
    if not mp4_path.exists():
        raise HTTPException(status_code=404, detail="No rendered MP4 found for this project")
    proj = load_project(project_id)
    slug = (proj.title if proj else project_id).lower().replace(" ", "_")
    return FileResponse(mp4_path, media_type="video/mp4", filename=f"{slug}_9x16.mp4")
