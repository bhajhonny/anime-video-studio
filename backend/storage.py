from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

from .demo_project import build_demo_project
from .models import StoryboardProject
from .storyboard import now_iso

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
PROJECTS_DIR = DATA_DIR / "projects"
OUTPUTS_DIR = BASE_DIR / "outputs"
UPLOADS_DIR = BASE_DIR / "uploads"
DEMO_ASSETS_DIR = BASE_DIR / "demo_assets"

for _d in (DATA_DIR, PROJECTS_DIR, OUTPUTS_DIR, UPLOADS_DIR, DEMO_ASSETS_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def save_project(project: StoryboardProject) -> StoryboardProject:
    project.updated_at = now_iso()
    path = PROJECTS_DIR / f"{project.id}.json"
    path.write_text(project.model_dump_json(indent=2), encoding="utf-8")
    return project


def load_project(project_id: str) -> Optional[StoryboardProject]:
    path = PROJECTS_DIR / f"{project_id}.json"
    if not path.exists():
        if project_id == "demo_crimson_snow":
            return save_project(build_demo_project())
        return None
    try:
        return StoryboardProject.model_validate_json(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def list_projects() -> List[StoryboardProject]:
    ensure_demo_project()
    projects: List[StoryboardProject] = []
    for p in sorted(PROJECTS_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            projects.append(StoryboardProject.model_validate_json(p.read_text(encoding="utf-8")))
        except Exception:
            continue
    return projects


def delete_project(project_id: str) -> bool:
    path = PROJECTS_DIR / f"{project_id}.json"
    if path.exists():
        path.unlink()
        return True
    return False


def ensure_demo_project() -> StoryboardProject:
    path = PROJECTS_DIR / "demo_crimson_snow.json"
    if not path.exists():
        return save_project(build_demo_project())
    proj = load_project("demo_crimson_snow")
    if proj is None:
        return save_project(build_demo_project())
    # If a demo MP4 was rendered externally by CLI, keep reference in sync
    mp4 = OUTPUTS_DIR / "demo_crimson_snow.mp4"
    if mp4.exists() and not proj.last_render_url:
        proj.last_render_path = str(mp4)
        proj.last_render_url = "/outputs/demo_crimson_snow.mp4"
        proj.last_render_duration = round(sum(s.duration_sec for s in proj.shots), 2)
        save_project(proj)
    return proj
