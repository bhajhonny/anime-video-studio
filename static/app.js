(() => {
  const MOOD_COLORS = {
    midnight_blue: "#284b7a",
    lantern_warm: "#c47d3b",
    storm_indigo: "#3c4373",
    crimson_clash: "#c93f32",
    blood_moon: "#7f1d27",
    golden_dawn: "#e7b269",
    dusk_amber: "#b87467",
    neon_rain: "#2a627c",
  };

  const SHOT_TYPES = [
    ["wide_establishing", "Wide Establishing"],
    ["medium_two_shot", "Medium Two-Shot"],
    ["wide_confrontation", "Wide Confrontation"],
    ["action_clash", "Action Clash"],
    ["reaction_closeup", "Reaction Close-up"],
    ["symbolic_closeup", "Symbolic Close-up"],
    ["rear_tracking_farewell", "Rear Farewell"],
  ];

  const CAMERA_MOVES = [
    ["slow_zoom_in", "Zoom In"],
    ["slow_zoom_out", "Zoom Out"],
    ["pan_left", "Pan Left"],
    ["pan_right", "Pan Right"],
    ["tilt_up", "Tilt Up"],
    ["tilt_down", "Tilt Down"],
    ["impact_shake", "Impact Shake"],
    ["static_breath", "Subtle Breath"],
  ];

  const PARTICLES = [
    ["snow", "Snow"],
    ["embers", "Embers"],
    ["rain", "Rain"],
    ["petals", "Petals"],
    ["dust_motes", "Dawn Motes"],
    ["none", "None"],
  ];

  const LIGHTINGS = [
    ["midnight_blue", "Midnight Blue"],
    ["lantern_warm", "Lantern Warm"],
    ["storm_indigo", "Storm Indigo"],
    ["crimson_clash", "Crimson Clash"],
    ["blood_moon", "Blood Moon"],
    ["golden_dawn", "Golden Dawn"],
    ["dusk_amber", "Dusk Amber"],
    ["neon_rain", "Neon Rain"],
  ];

  const state = {
    capabilities: null,
    projects: [],
    project: null,
    activeShotIdx: 0,
    uploadTargetShotId: null,
    monitorMode: "preview",
    playing: false,
    playTime: 0,
    lastFrameTs: 0,
    imageCache: new Map(),
    particles: [],
    activeJobId: null,
    pollTimer: null,
  };

  const $ = (id) => document.getElementById(id);

  function showToast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.remove("show"), 2600);
  }

  function fmtTime(sec) {
    const s = Math.max(0, Math.floor(sec));
    const mm = String(Math.floor(s / 60)).padStart(2, "0");
    const ss = String(s % 60).padStart(2, "0");
    return `${mm}:${ss}`;
  }

  function totalDuration() {
    if (!state.project || !state.project.shots) return 0;
    return state.project.shots.reduce((acc, sh) => acc + Number(sh.duration_sec || 0), 0);
  }

  function updateWordCount() {
    const text = $("scriptInput").value.trim();
    const words = text ? text.split(/\s+/).length : 0;
    $("scriptWordCount").textContent = `${words} words`;
  }

  async function api(path, opts = {}) {
    const resp = await fetch(path, opts);
    if (!resp.ok) {
      let detail = `Request failed (${resp.status})`;
      try {
        const j = await resp.json();
        detail = j.detail || detail;
      } catch (_) {}
      throw new Error(detail);
    }
    const ct = resp.headers.get("content-type") || "";
    return ct.includes("application/json") ? resp.json() : resp.text();
  }

  async function bootstrap() {
    try {
      state.capabilities = await api("/api/capabilities");
      state.projects = await api("/api/projects");
      renderCapabilities();
      renderProjectSelect();
      if (state.projects.length > 0) {
        loadProjectIntoUI(state.projects[0]);
      }
      initParticles();
      requestAnimationFrame(previewLoop);
    } catch (err) {
      showToast(`Startup error: ${err.message}`);
    }
  }

  function renderCapabilities() {
    const cap = state.capabilities;
    if (!cap) return;

    $("ffmpegDot").style.background = cap.ffmpeg_available ? "var(--ok)" : "var(--vermilion)";

    const styleSel = $("stylePreset");
    styleSel.innerHTML = cap.style_presets
      .map((p) => `<option value="${p.id}">${p.name}</option>`)
      .join("");

    const provSel = $("providerSelect");
    const imgProvs = cap.providers.filter((p) => p.kind === "image" || !p.kind);
    provSel.innerHTML = imgProvs
      .map((p) => `<option value="${p.id}">${p.name}${p.configured ? "" : " (key)"}</option>`)
      .join("");

    const vidSel = $("videoProviderSelect");
    if (vidSel) {
      const vidProvs = cap.providers.filter((p) => p.kind === "video");
      vidSel.innerHTML = vidProvs
        .map((p) => `<option value="${p.id}">${p.name.split("(")[0].trim()}${p.configured ? "" : " (key)"}</option>`)
        .join("");
    }

    const exRow = $("exampleChips");
    exRow.innerHTML = "";
    cap.examples.forEach((ex) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip";
      btn.textContent = ex.title.split("(")[0].trim();
      btn.addEventListener("click", () => {
        $("scriptTitle").value = ex.title;
        $("scriptInput").value = ex.script;
        $("stylePreset").value = ex.style_preset;
        updateWordCount();
        showToast(`Loaded "${ex.title}" — click Generate Storyboard`);
      });
      exRow.appendChild(btn);
    });

    const pList = $("providersList");
    pList.innerHTML = cap.providers
      .map(
        (p) => `
      <div class="provider-row">
        <div>
          <div style="font-weight: 600;">${p.name} <span class="mono-meta">&middot; ${p.mode}</span></div>
          <div style="font-size: 12px; color: var(--ink-muted); margin-top: 2px;">${p.detail}</div>
        </div>
        <div class="${p.configured ? "badge-ok" : "badge-env"}">
          ${p.configured ? "READY" : p.env_var || "NOT SET"}
        </div>
      </div>`
      )
      .join("");
  }

  function renderProjectSelect() {
    const sel = $("projectSelect");
    sel.innerHTML = state.projects
      .map((p) => `<option value="${p.id}">${p.title}</option>`)
      .join("");
    if (state.project) {
      sel.value = state.project.id;
    }
  }

  function preloadImages(project) {
    project.shots.forEach((s) => {
      if (s.asset_url && s.asset_kind !== "video" && !state.imageCache.has(s.asset_url)) {
        const img = new Image();
        img.src = s.asset_url;
        img.onload = () => state.imageCache.set(s.asset_url, img);
      }
    });
  }

  function loadProjectIntoUI(project) {
    state.project = structuredClone(project);
    state.activeShotIdx = 0;
    state.playTime = 0;
    state.playing = false;
    $("btnPlayPause").textContent = "Play";

    preloadImages(state.project);

    $("scriptTitle").value = project.title || "";
    $("scriptInput").value = project.script_text || "";
    $("stylePreset").value = project.style_preset || "winter_cel_anime";
    updateWordCount();

    $("boardTitle").textContent = project.title;
    $("boardSummary").textContent = project.arc_summary || `${project.shots.length} shots`;

    const st = project.settings || {};
    $("aspectSelect").value = st.aspect_ratio || "9:16";
    $("resSelect").value = st.resolution || "720p";
    $("audioSelect").value = st.audio_mode || "voiceover_and_ambience";
    $("providerSelect").value = st.visual_provider || "demo_or_upload";
    if ($("videoProviderSelect")) $("videoProviderSelect").value = st.video_provider || "fal_video";
    if ($("autoFitToggle")) $("autoFitToggle").checked = st.auto_fit_dialogue !== false;
    $("captionsToggle").checked = Boolean(st.captions_enabled);
    updateAspectFrame();

    renderCharacters();
    renderFilmstrip();
    renderShots();
    renderMonitorState();
  }

  function updateAspectFrame() {
    const asp = $("aspectSelect").value;
    const frame = $("phoneFrame");
    const canvas = $("previewCanvas");
    frame.classList.remove("aspect-16x9", "aspect-1x1");
    if (asp === "16:9") {
      frame.classList.add("aspect-16x9");
      canvas.width = 640;
      canvas.height = 360;
    } else if (asp === "1:1") {
      frame.classList.add("aspect-1x1");
      canvas.width = 480;
      canvas.height = 480;
    } else {
      canvas.width = 360;
      canvas.height = 640;
    }
    $("monitorMeta").textContent = `${asp} · ${$("resSelect").value} · 24 fps`;
  }

  let previewAudioEl = null;
  async function playVoicePreview(voiceId, rate, text, btn) {
    const oldLabel = btn ? btn.textContent : "";
    if (btn) {
      btn.disabled = true;
      btn.textContent = "...";
    }
    try {
      const res = await api("/api/voices/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ voice_id: voiceId, rate: rate || "+0%", text }),
      });
      if (!previewAudioEl) previewAudioEl = new Audio();
      previewAudioEl.pause();
      previewAudioEl.src = res.audio_url;
      await previewAudioEl.play();
    } catch (err) {
      showToast(`Voice preview error: ${err.message}`);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = oldLabel;
      }
    }
  }

  function renderCharacters() {
    const chars = state.project?.characters || [];
    const voices = state.capabilities?.voices || [
      { id: "en-US-AndrewNeural", label: "Andrew — Calm Hero (Male)" },
      { id: "en-GB-RyanNeural", label: "Ryan — Cold Villain (UK Male)" },
      { id: "en-US-AvaNeural", label: "Ava — Determined Heroine (Female)" },
      { id: "en-US-EricNeural", label: "Eric — Energetic Youth (Male)" },
    ];
    $("charCount").textContent = `${chars.length} locked`;
    const list = $("charList");
    list.innerHTML = "";
    chars.forEach((c, idx) => {
      const row = document.createElement("div");
      row.className = "char-row";
      const voiceOpts = voices
        .map((v) => `<option value="${v.id}" ${v.id === c.voice_id ? "selected" : ""}>${v.label}</option>`)
        .join("");
      row.innerHTML = `
        <div class="char-top">
          <span class="char-swatch" style="background:${c.palette || "#94a3b8"}"></span>
          <span class="char-name">${c.name}</span>
          <span class="char-role">${c.role}</span>
        </div>
        <div class="char-voice-row">
          <select class="char-voice-select" data-voice-idx="${idx}" aria-label="${c.name} voice">${voiceOpts}</select>
          <button type="button" class="btn btn-sm" data-listen-char="${idx}" title="Preview ${c.name}'s voice">Listen</button>
        </div>
        <textarea class="char-anchor" rows="2" data-char-idx="${idx}">${c.visual_anchor}</textarea>
      `;
      row.querySelector("select").addEventListener("change", (e) => {
        state.project.characters[idx].voice_id = e.target.value;
      });
      row.querySelector(`[data-listen-char="${idx}"]`).addEventListener("click", (e) => {
        const ch = state.project.characters[idx];
        const sampleLine =
          (state.project.shots || []).find((s) => (s.speaker || "").toLowerCase() === ch.name.toLowerCase() && s.dialogue)?.dialogue ||
          `I am ${ch.name}. Stand ready before the moon rises.`;
        playVoicePreview(ch.voice_id || "en-US-AndrewNeural", ch.voice_rate || "+0%", sampleLine, e.target);
      });
      row.querySelector("textarea").addEventListener("input", (e) => {
        state.project.characters[idx].visual_anchor = e.target.value;
      });
      list.appendChild(row);
    });
  }

  function renderFilmstrip() {
    const shots = state.project?.shots || [];
    const total = Math.max(0.1, totalDuration());
    $("totalRuntime").textContent = `${total.toFixed(1)}s`;
    const strip = $("filmstrip");
    strip.innerHTML = "";
    shots.forEach((sh, idx) => {
      const seg = document.createElement("div");
      seg.className = "filmstrip-seg";
      seg.style.width = `${(sh.duration_sec / total) * 100}%`;
      seg.style.background = MOOD_COLORS[sh.lighting_mood] || "#284b7a";
      seg.title = `Shot ${idx + 1}: ${sh.title} (${sh.duration_sec}s · ${sh.lighting_mood})`;
      seg.addEventListener("click", () => jumpToShot(idx));
      strip.appendChild(seg);
    });
    $("scrubBar").max = String(total.toFixed(1));
  }

  function makeSelectHtml(options, selected) {
    return options
      .map(([v, label]) => `<option value="${v}" ${v === selected ? "selected" : ""}>${label}</option>`)
      .join("");
  }

  function renderShots() {
    const shots = state.project?.shots || [];
    const sfxOptions = (state.capabilities?.sfx_cues || [{ id: "wind_soft", label: "Winter Wind" }]).map((x) => [x.id, x.label]);
    const list = $("shotList");
    list.innerHTML = "";

    shots.forEach((sh, idx) => {
      const card = document.createElement("article");
      card.className = `shot-card ${idx === state.activeShotIdx ? "active" : ""}`;
      card.dataset.shotIdx = String(idx);

      const mediaHtml = sh.asset_url
        ? sh.asset_kind === "video"
          ? `<video src="${sh.asset_url}" muted loop autoplay playsinline></video>`
          : `<img src="${sh.asset_url}" alt="${sh.title}" loading="lazy" />`
        : `<div class="shot-thumb-empty">No frame yet<br/>Upload or Synthesize</div>`;

      const speakerOpts = [
        ["", "Narrator / Default"],
        ...(state.project.characters || []).map((c) => [c.name, c.name]),
      ];

      card.innerHTML = `
        <div class="shot-thumb-wrap" data-jump="${idx}" title="Click to preview shot">
          ${mediaHtml}
          <span class="shot-index-badge">${String(idx + 1).padStart(2, "0")}${sh.asset_kind === "video" ? " · MP4" : ""}</span>
          <span class="shot-dur-badge">${Number(sh.duration_sec).toFixed(1)}s</span>
        </div>
        <div class="shot-body">
          <div class="shot-top">
            <input class="shot-title-input" type="text" value="${escapeAttr(sh.title)}" data-field="title" />
            <button class="btn btn-sm" type="button" data-upload="${sh.id}">Upload</button>
            <button class="btn btn-sm" type="button" data-gen="${sh.id}">Frame</button>
            <button class="btn btn-sm btn-primary" type="button" data-animate="${sh.id}" title="Animate characters using configured I2V API">Animate</button>
          </div>
          <textarea class="shot-beat-input" rows="2" data-field="beat_summary">${escapeHtml(sh.beat_summary)}</textarea>
          <div class="dialogue-row">
            <select data-field="speaker" aria-label="Speaker">${makeSelectHtml(speakerOpts, sh.speaker || "")}</select>
            <input type="text" data-field="dialogue" value="${escapeAttr(sh.dialogue || "")}" placeholder='Spoken dialogue line (e.g. "Step back!")' />
            <button class="btn btn-sm" type="button" data-listen-shot="${idx}" title="Preview spoken dialogue">Listen</button>
          </div>
          <div class="shot-controls">
            <label class="mini-field"><span>Shot</span><select data-field="shot_type">${makeSelectHtml(SHOT_TYPES, sh.shot_type)}</select></label>
            <label class="mini-field"><span>Camera</span><select data-field="camera_move">${makeSelectHtml(CAMERA_MOVES, sh.camera_move)}</select></label>
            <label class="mini-field"><span>Lighting</span><select data-field="lighting_mood">${makeSelectHtml(LIGHTINGS, sh.lighting_mood)}</select></label>
            <label class="mini-field"><span>SFX Cue</span><select data-field="sfx_cue">${makeSelectHtml(sfxOptions, sh.sfx_cue || "wind_soft")}</select></label>
          </div>
          <div class="shot-prompt-toggle">
            <label style="display:inline-flex;align-items:center;gap:6px;font-size:11.5px;color:var(--ink-muted);">
              Duration
              <input type="number" min="1.5" max="20" step="0.5" value="${sh.duration_sec}" data-field="duration_sec" style="width:58px;background:var(--surface-input);border:1px solid var(--line-soft);border-radius:4px;padding:2px 5px;color:var(--ink);" />
              s
            </label>
            <label style="display:inline-flex;align-items:center;gap:5px;font-size:11.5px;color:var(--ink-muted);">
              Particles
              <select data-field="particles" style="background:var(--surface-input);border:1px solid var(--line-soft);border-radius:4px;padding:2px 5px;color:var(--ink);font-size:11.5px;">${makeSelectHtml(PARTICLES, sh.particles)}</select>
            </label>
            <button type="button" class="btn btn-sm btn-ghost" data-toggle-prompt="${idx}">Prompts</button>
          </div>
          <div class="hidden" id="promptBox_${idx}" style="display:flex;flex-direction:column;gap:6px;">
            <textarea class="shot-prompt-box" data-field="motion_prompt" placeholder="Character motion & lip-sync prompt for I2V...">${escapeHtml(sh.motion_prompt || "")}</textarea>
            <textarea class="shot-prompt-box" data-field="image_prompt" placeholder="Keyframe image prompt...">${escapeHtml(sh.image_prompt)}</textarea>
          </div>
        </div>
      `;

      card.querySelector("[data-jump]").addEventListener("click", () => jumpToShot(idx));
      card.querySelectorAll("[data-field]").forEach((el) => {
        el.addEventListener("change", () => {
          const field = el.dataset.field;
          const val = field === "duration_sec" ? Math.max(1.5, Math.min(20, Number(el.value) || 4)) : el.value;
          state.project.shots[idx][field] = val;
          if (field === "duration_sec" || field === "lighting_mood") {
            renderFilmstrip();
            if (field === "duration_sec") {
              card.querySelector(".shot-dur-badge").textContent = `${Number(val).toFixed(1)}s`;
            }
          }
        });
      });

      card.querySelector(`[data-toggle-prompt="${idx}"]`).addEventListener("click", () => {
        card.querySelector(`#promptBox_${idx}`).classList.toggle("hidden");
      });

      card.querySelector(`[data-listen-shot="${idx}"]`).addEventListener("click", (e) => {
        const curShot = state.project.shots[idx];
        const text = (curShot.dialogue || curShot.narration || curShot.beat_summary || "").trim();
        if (!text) {
          showToast("Type a dialogue line first");
          return;
        }
        const spk = (curShot.speaker || "").toLowerCase();
        const ch = (state.project.characters || []).find((c) => c.name.toLowerCase() === spk);
        playVoicePreview(ch?.voice_id || "en-US-GuyNeural", ch?.voice_rate || "+0%", text, e.target);
      });

      card.querySelector(`[data-upload="${sh.id}"]`).addEventListener("click", () => {
        state.uploadTargetShotId = sh.id;
        $("hiddenFileInput").click();
      });

      card.querySelector(`[data-gen="${sh.id}"]`).addEventListener("click", async (e) => {
        e.target.disabled = true;
        try {
          const provider = $("providerSelect").value;
          const res = await api(`/api/projects/${state.project.id}/generate-assets`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ provider, shot_ids: [sh.id], overwrite: true }),
          });
          state.project = res.project;
          preloadImages(state.project);
          renderShots();
          showToast(`Updated frame for Shot ${idx + 1}`);
        } catch (err) {
          showToast(`Frame error: ${err.message}`);
        } finally {
          e.target.disabled = false;
        }
      });

      card.querySelector(`[data-animate="${sh.id}"]`).addEventListener("click", async (e) => {
        e.target.disabled = true;
        e.target.textContent = "Animating...";
        try {
          await saveCurrentProject();
          const videoProvider = $("videoProviderSelect")?.value || "fal_video";
          const res = await api(`/api/projects/${state.project.id}/animate-shots`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ provider: videoProvider, shot_ids: [sh.id], overwrite: true }),
          });
          state.project = res.project;
          renderShots();
          showToast(`Shot ${idx + 1} animated to MP4 clip!`);
        } catch (err) {
          showToast(err.message);
        } finally {
          e.target.disabled = false;
          e.target.textContent = "Animate";
        }
      });

      list.appendChild(card);
    });
  }

  function jumpToShot(idx) {
    state.activeShotIdx = idx;
    let t = 0;
    for (let i = 0; i < idx; i++) t += Number(state.project.shots[i].duration_sec || 0);
    state.playTime = t + 0.05;
    state.monitorMode = "preview";
    renderMonitorState();
    document.querySelectorAll(".shot-card").forEach((c, i) => c.classList.toggle("active", i === idx));
  }

  function renderMonitorState() {
    const isPreview = state.monitorMode === "preview";
    $("tabPreview").classList.toggle("active", isPreview);
    $("tabMp4").classList.toggle("active", !isPreview);
    $("previewCanvas").classList.toggle("hidden", !isPreview);
    $("previewControls").classList.toggle("hidden", !isPreview);

    const mp4Url = state.project?.last_render_url;
    const dlBtn = $("btnDownloadMp4");
    if (mp4Url) {
      dlBtn.classList.remove("hidden");
      dlBtn.href = `/api/projects/${state.project.id}/download`;
    } else {
      dlBtn.classList.add("hidden");
    }

    if (!isPreview) {
      if (mp4Url) {
        const video = $("mp4Player");
        if (video.getAttribute("src") !== mp4Url) video.setAttribute("src", mp4Url);
        video.classList.remove("hidden");
        $("mp4Empty").classList.add("hidden");
      } else {
        $("mp4Player").classList.add("hidden");
        $("mp4Empty").classList.remove("hidden");
      }
    } else {
      $("mp4Player").classList.add("hidden");
      $("mp4Empty").classList.add("hidden");
    }
  }

  function initParticles() {
    state.particles = Array.from({ length: 52 }, () => ({
      x: Math.random(),
      y: Math.random(),
      r: 0.9 + Math.random() * 2.2,
      vx: -0.02 + Math.random() * 0.04,
      vy: 0.05 + Math.random() * 0.14,
      phase: Math.random() * Math.PI * 2,
    }));
  }

  function getShotAtTime(t) {
    const shots = state.project?.shots || [];
    let acc = 0;
    for (let i = 0; i < shots.length; i++) {
      const dur = Number(shots[i].duration_sec || 4);
      if (t <= acc + dur || i === shots.length - 1) {
        return { shot: shots[i], idx: i, localT: Math.max(0, t - acc), progress: Math.min(1, Math.max(0, (t - acc) / dur)) };
      }
      acc += dur;
    }
    return null;
  }

  function previewLoop(ts) {
    requestAnimationFrame(previewLoop);
    if (!state.lastFrameTs) state.lastFrameTs = ts;
    const dt = Math.min(0.1, (ts - state.lastFrameTs) / 1000);
    state.lastFrameTs = ts;

    if (!state.project || !state.project.shots.length || state.monitorMode !== "preview") return;

    const total = Math.max(0.5, totalDuration());
    if (state.playing) {
      state.playTime = (state.playTime + dt) % total;
    }
    $("scrubBar").value = state.playTime.toFixed(1);
    $("timecode").textContent = `${fmtTime(state.playTime)} / ${fmtTime(total)}`;

    const cur = getShotAtTime(state.playTime);
    if (!cur) return;

    if (cur.idx !== state.activeShotIdx && state.playing) {
      state.activeShotIdx = cur.idx;
      document.querySelectorAll(".shot-card").forEach((c, i) => c.classList.toggle("active", i === cur.idx));
    }

    const canvas = $("previewCanvas");
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    const { shot, progress, localT } = cur;

    // Background mood fill
    ctx.fillStyle = MOOD_COLORS[shot.lighting_mood] || "#1a2436";
    ctx.fillRect(0, 0, w, h);

    // Draw image with Ken Burns transform
    const img = shot.asset_url ? state.imageCache.get(shot.asset_url) : null;
    if (img && img.complete && img.naturalWidth > 0) {
      const e = 0.5 - 0.5 * Math.cos(Math.PI * progress);
      let scale = 1.08;
      let ox = 0;
      let oy = 0;
      if (shot.camera_move === "slow_zoom_in") scale = 1.02 + 0.1 * e;
      else if (shot.camera_move === "slow_zoom_out") scale = 1.12 - 0.1 * e;
      else if (shot.camera_move === "pan_left") ox = (0.5 - e) * w * 0.08;
      else if (shot.camera_move === "pan_right") ox = (e - 0.5) * w * 0.08;
      else if (shot.camera_move === "impact_shake") {
        scale = 1.1;
        const amp = w * 0.015 * Math.exp(-Math.abs(progress - 0.42) * 3.0);
        ox = Math.sin(localT * 52) * amp;
        oy = Math.cos(localT * 46) * amp;
      }

      const cover = Math.max(w / img.naturalWidth, h / img.naturalHeight) * scale;
      const dw = img.naturalWidth * cover;
      const dh = img.naturalHeight * cover;
      ctx.drawImage(img, (w - dw) / 2 + ox, (h - dh) / 2 + oy, dw, dh);
    } else {
      ctx.fillStyle = "rgba(255,255,255,0.7)";
      ctx.font = "600 14px 'Instrument Sans', sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(shot.title, w / 2, h / 2 - 8);
      ctx.fillStyle = "rgba(255,255,255,0.45)";
      ctx.font = "12px 'JetBrains Mono', monospace";
      ctx.fillText(shot.lighting_mood.replace("_", " "), w / 2, h / 2 + 14);
    }

    // Subtle atmospheric particles
    if (shot.particles && shot.particles !== "none") {
      const tSec = ts / 1000;
      ctx.save();
      state.particles.forEach((p) => {
        let px = ((p.x + p.vx * tSec) % 1 + 1) % 1;
        let py = ((p.y + (shot.particles === "embers" ? -p.vy : p.vy) * tSec) % 1 + 1) % 1;
        const x = px * w + Math.sin(tSec * 1.7 + p.phase) * 8;
        const y = py * h;
        if (shot.particles === "embers") {
          ctx.fillStyle = "rgba(255, 190, 82, 0.85)";
          ctx.beginPath();
          ctx.arc(x, y, p.r, 0, Math.PI * 2);
          ctx.fill();
        } else if (shot.particles === "rain") {
          ctx.strokeStyle = "rgba(205, 228, 255, 0.45)";
          ctx.lineWidth = 1.2;
          ctx.beginPath();
          ctx.moveTo(x, y);
          ctx.lineTo(x - 4, y + 16);
          ctx.stroke();
        } else if (shot.particles === "petals") {
          ctx.fillStyle = "rgba(255, 198, 212, 0.78)";
          ctx.beginPath();
          ctx.ellipse(x, y, p.r * 2.1, p.r, p.phase, 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.fillStyle = shot.particles === "dust_motes" ? "rgba(255,244,200,0.5)" : "rgba(240,248,255,0.65)";
          ctx.beginPath();
          ctx.arc(x, y, p.r, 0, Math.PI * 2);
          ctx.fill();
        }
      });
      ctx.restore();
    }

    // Optional caption overlay (matches toggle)
    if ($("captionsToggle").checked && (shot.dialogue || shot.narration)) {
      ctx.save();
      ctx.font = "700 13px 'Instrument Sans', sans-serif";
      ctx.textAlign = "center";
      ctx.shadowColor = "rgba(0,0,0,0.9)";
      ctx.shadowBlur = 6;
      ctx.fillStyle = "#fffcf2";
      const txt = (shot.dialogue || shot.narration).slice(0, 62);
      ctx.fillText(txt, w / 2, h * 0.82, w - 28);
      ctx.restore();
    }
  }

  function gatherSettings() {
    return {
      aspect_ratio: $("aspectSelect").value,
      resolution: $("resSelect").value,
      fps: 24,
      audio_mode: $("audioSelect").value,
      voice_name: "en-US-GuyNeural",
      auto_fit_dialogue: $("autoFitToggle") ? $("autoFitToggle").checked : true,
      captions_enabled: $("captionsToggle").checked,
      style_preset: $("stylePreset").value,
      visual_provider: $("providerSelect").value,
      video_provider: $("videoProviderSelect") ? $("videoProviderSelect").value : "fal_video",
      default_transition: "hard_cut",
    };
  }

  async function saveCurrentProject() {
    if (!state.project) return;
    state.project.title = $("scriptTitle").value.trim() || state.project.title;
    state.project.script_text = $("scriptInput").value;
    state.project.style_preset = $("stylePreset").value;
    state.project.settings = gatherSettings();
    const saved = await api(`/api/projects/${state.project.id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(state.project),
    });
    state.project = saved;
    const idx = state.projects.findIndex((p) => p.id === saved.id);
    if (idx >= 0) state.projects[idx] = saved;
    renderProjectSelect();
    return saved;
  }

  function escapeHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function escapeAttr(s) {
    return escapeHtml(s).replace(/"/g, "&quot;");
  }

  // Event bindings
  $("scriptInput").addEventListener("input", updateWordCount);
  $("aspectSelect").addEventListener("change", updateAspectFrame);
  $("resSelect").addEventListener("change", updateAspectFrame);

  $("projectSelect").addEventListener("change", async (e) => {
    const p = await api(`/api/projects/${e.target.value}`);
    loadProjectIntoUI(p);
  });

  $("btnParseScript").addEventListener("click", async () => {
    const scriptText = $("scriptInput").value.trim();
    if (!scriptText) {
      showToast("Paste a script first");
      return;
    }
    const btn = $("btnParseScript");
    btn.disabled = true;
    btn.textContent = "Directing Storyboard...";
    try {
      const proj = await api("/api/projects/parse", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: $("scriptTitle").value.trim() || "Untitled Anime Story",
          script_text: scriptText,
          style_preset: $("stylePreset").value,
          use_llm: $("useLlmToggle").checked,
        }),
      });
      state.projects.unshift(proj);
      renderProjectSelect();
      loadProjectIntoUI(proj);
      showToast(`Created ${proj.shots.length}-shot storyboard`);
    } catch (err) {
      showToast(`Parse failed: ${err.message}`);
    } finally {
      btn.disabled = false;
      btn.textContent = "Generate Storyboard";
    }
  });

  $("btnSaveProject").addEventListener("click", async () => {
    try {
      await saveCurrentProject();
      showToast("Project saved");
    } catch (err) {
      showToast(`Save failed: ${err.message}`);
    }
  });

  $("btnGenerateAllFrames").addEventListener("click", async () => {
    if (!state.project) return;
    const btn = $("btnGenerateAllFrames");
    btn.disabled = true;
    try {
      await saveCurrentProject();
      const res = await api(`/api/projects/${state.project.id}/generate-assets`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ provider: $("providerSelect").value, overwrite: false }),
      });
      state.project = res.project;
      preloadImages(state.project);
      renderShots();
      showToast(res.updated_count > 0 ? `Synthesized ${res.updated_count} missing frames` : "All shots already have frames");
    } catch (err) {
      showToast(`Error: ${err.message}`);
    } finally {
      btn.disabled = false;
    }
  });

  if ($("btnAnimateAll")) {
    $("btnAnimateAll").addEventListener("click", async () => {
      if (!state.project) return;
      const btn = $("btnAnimateAll");
      btn.disabled = true;
      btn.textContent = "Animating...";
      try {
        await saveCurrentProject();
        const videoProvider = $("videoProviderSelect")?.value || "fal_video";
        const res = await api(`/api/projects/${state.project.id}/animate-shots`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ provider: videoProvider, overwrite: false }),
        });
        state.project = res.project;
        renderShots();
        showToast(res.animated_count > 0 ? `Animated ${res.animated_count} shots!` : "All shots already animated");
      } catch (err) {
        showToast(err.message);
      } finally {
        btn.disabled = false;
        btn.textContent = "Animate All (I2V)";
      }
    });
  }

  $("hiddenFileInput").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file || !state.uploadTargetShotId || !state.project) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await api(`/api/projects/${state.project.id}/shots/${state.uploadTargetShotId}/upload`, {
        method: "POST",
        body: fd,
      });
      state.project = res.project;
      preloadImages(state.project);
      renderShots();
      showToast("Uploaded custom frame");
    } catch (err) {
      showToast(`Upload failed: ${err.message}`);
    } finally {
      e.target.value = "";
      state.uploadTargetShotId = null;
    }
  });

  $("btnPlayPause").addEventListener("click", () => {
    state.playing = !state.playing;
    $("btnPlayPause").textContent = state.playing ? "Pause" : "Play";
  });

  $("scrubBar").addEventListener("input", (e) => {
    state.playTime = Number(e.target.value) || 0;
  });

  $("tabPreview").addEventListener("click", () => {
    state.monitorMode = "preview";
    renderMonitorState();
  });

  $("tabMp4").addEventListener("click", () => {
    state.monitorMode = "mp4";
    renderMonitorState();
  });

  $("btnRenderMp4").addEventListener("click", async () => {
    if (!state.project) return;
    const btn = $("btnRenderMp4");
    btn.disabled = true;
    $("renderProgressWrap").classList.remove("hidden");
    $("renderProgressFill").style.width = "4%";
    $("renderStatusMsg").textContent = "Saving storyboard & queuing FFmpeg...";

    try {
      await saveCurrentProject();
      const job = await api(`/api/projects/${state.project.id}/render`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ settings: gatherSettings() }),
      });
      state.activeJobId = job.job_id;
      clearInterval(state.pollTimer);
      state.pollTimer = setInterval(async () => {
        try {
          const j = await api(`/api/jobs/${state.activeJobId}`);
          $("renderProgressFill").style.width = `${Math.round((j.progress || 0) * 100)}%`;
          $("renderStatusMsg").textContent = j.message || j.status;
          if (j.status === "completed") {
            clearInterval(state.pollTimer);
            btn.disabled = false;
            state.project.last_render_url = j.video_url;
            state.project.last_render_duration = j.duration_sec;
            state.monitorMode = "mp4";
            renderMonitorState();
            showToast("MP4 rendered and ready");
          } else if (j.status === "failed") {
            clearInterval(state.pollTimer);
            btn.disabled = false;
            showToast(`Render failed: ${j.error || j.message}`);
          }
        } catch (err) {
          clearInterval(state.pollTimer);
          btn.disabled = false;
        }
      }, 900);
    } catch (err) {
      btn.disabled = false;
      $("renderStatusMsg").textContent = err.message;
      showToast(`Render error: ${err.message}`);
    }
  });

  function buildLocalPromptPack(proj) {
    const lines = [
      `# ${proj.title} — 9:16 Anime Prompt Pack`,
      `# Arc: ${proj.arc_summary || ""}`,
      "",
      "## Character Consistency Anchors",
      ...(proj.characters || []).map((c) => `- ${c.name} (${c.role}): ${c.visual_anchor}`),
      "",
      "## Shot-by-Shot Generation Prompts (Veo / Kling / Runway / Imagen / Muse / Midjourney)",
    ];
    (proj.shots || []).forEach((s, i) => {
      lines.push(
        "",
        `### Shot ${String(i + 1).padStart(2, "0")}: ${s.title} (${Number(s.duration_sec).toFixed(1)}s | ${s.shot_type} | ${s.camera_move} | ${s.lighting_mood})`,
        `Beat: ${s.beat_summary}`,
        `Image Prompt: ${s.image_prompt}`,
        `Video Prompt: ${s.video_prompt || s.image_prompt}`,
        `Negative Prompt: ${s.negative_prompt || ""}`
      );
    });
    return lines.join("\n");
  }

  $("btnProviders").addEventListener("click", () => $("providersModal").classList.add("open"));
  $("btnExportPrompts").addEventListener("click", async () => {
    if (!state.project) return;
    let md = "";
    try {
      await saveCurrentProject();
      md = await api(`/api/projects/${state.project.id}/export-prompts`);
    } catch (err) {
      md = buildLocalPromptPack(state.project);
      showToast("Opened local prompt pack");
    }
    $("promptExportText").textContent = md;
    $("promptModal").classList.add("open");
  });

  $("btnCopyPrompts").addEventListener("click", async () => {
    await navigator.clipboard.writeText($("promptExportText").textContent);
    showToast("Prompt pack copied to clipboard");
  });

  document.querySelectorAll("[data-close]").forEach((btn) => {
    btn.addEventListener("click", () => $(btn.dataset.close).classList.remove("open"));
  });

  document.querySelectorAll(".modal-backdrop").forEach((m) => {
    m.addEventListener("click", (e) => {
      if (e.target === m) m.classList.remove("open");
    });
  });

  bootstrap();
})();
