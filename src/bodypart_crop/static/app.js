(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const state = {
    jobs: [],
    jobId: null,
    job: null,
    candidates: [],
    counts: {},
    filterStatus: "all",
    filterTarget: "all",
    search: "",
    selected: new Set(),
    lightboxId: null,
    pollTimer: null,
    lastJobSignature: "",
  };

  const STATUS_CN = {
    queued: "排队中", scanning: "扫描中", completed: "已完成", failed: "失败",
    pending: "待审", keep: "保留", delete: "删除",
  };
  const TARGET_CN = {
    face: "脸部", head: "头部", forehead: "额头", eyebrows: "眉毛",
    left_eyebrow: "左眉", right_eyebrow: "右眉", eyes: "眼睛", left_eye: "左眼",
    right_eye: "右眼", cheeks: "脸颊", left_cheek: "左脸颊", right_cheek: "右脸颊",
    nose: "鼻子", mouth: "嘴部", chin: "下巴", jaw: "下颌", ears: "耳朵",
    left_ear: "左耳", right_ear: "右耳",
    neck: "颈部", shoulders: "肩部", chest: "胸部", abdomen: "腹部", back: "背部",
    waist: "腰部", hips: "髋部", pelvis: "骨盆", buttocks: "臀部", armpits: "腋窝",
    torso: "躯干", upper_body: "上半身", body: "全身",
    arms: "手臂", left_arm: "左臂", right_arm: "右臂", upper_arm: "大臂",
    left_upper_arm: "左大臂", right_upper_arm: "右大臂", forearms: "前臂",
    left_forearm: "左前臂", right_forearm: "右前臂", elbows: "肘部",
    left_elbow: "左肘", right_elbow: "右肘", wrists: "手腕", left_wrist: "左腕",
    right_wrist: "右腕", hands: "手部", left_hand: "左手", right_hand: "右手",
    palms: "手掌", left_palm: "左手掌", right_palm: "右手掌", fingers: "手指",
    left_fingers: "左手指", right_fingers: "右手指", thumbs: "拇指",
    left_thumb: "左拇指", right_thumb: "右拇指",
    legs: "腿部", left_leg: "左腿", right_leg: "右腿", thighs: "大腿",
    left_thigh: "左大腿", right_thigh: "右大腿", knees: "膝盖", left_knee: "左膝",
    right_knee: "右膝", calves: "小腿", left_calf: "左小腿", right_calf: "右小腿",
    shins: "胫骨/小腿前侧", left_shin: "左胫骨", right_shin: "右胫骨", ankles: "脚踝",
    left_ankle: "左踝", right_ankle: "右踝", feet: "脚部", left_foot: "左脚",
    right_foot: "右脚", toes: "脚趾", left_toes: "左脚趾", right_toes: "右脚趾",
    heels: "脚跟", left_heel: "左脚跟", right_heel: "右脚跟", soles: "足底",
    left_sole: "左足底", right_sole: "右足底",
  };

  function esc(value) {
    return String(value == null ? "" : value)
      .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;").replaceAll("'", "&#39;");
  }

  async function api(path, options = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    let data = null;
    try { data = await res.json(); } catch (_) { data = null; }
    if (!res.ok) {
      throw new Error((data && data.error) || `HTTP ${res.status}`);
    }
    return data;
  }

  let toastTimer = null;
  function toast(message, isError = false) {
    const el = $("toast");
    el.textContent = message;
    el.classList.toggle("error", isError);
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 3500);
  }

  function mediaUrl(candidate, kind) {
    return `/api/jobs/${encodeURIComponent(state.jobId)}/candidates/${encodeURIComponent(candidate.id)}/${kind}`;
  }

  function visibleCandidates() {
    const needle = state.search.trim().toLowerCase();
    return state.candidates
      .filter((c) => {
        if (state.filterStatus === "upscaled") {
          if (!c.upscaled) return false;
        } else if (state.filterStatus !== "all" && c.status !== state.filterStatus) {
          return false;
        }
        if (state.filterTarget !== "all" && c.target !== state.filterTarget) return false;
        if (needle) {
          const hay = `${c.id} ${c.source} ${c.target} ${c.label}`.toLowerCase();
          if (!hay.includes(needle)) return false;
        }
        return true;
      })
      .sort((a, b) => {
        const up = Number(Boolean(a.upscaled)) - Number(Boolean(b.upscaled));
        if (up !== 0) return up;
        return Number(b.score || 0) - Number(a.score || 0);
      });
  }

  function renderJobPanel() {
    const job = state.job;
    const badge = $("job-status");
    if (!job) {
      badge.textContent = "空闲";
      badge.className = "badge";
      $("job-progress-text").textContent = "还没有扫描任务";
      $("job-counts").textContent = "";
      $("job-progress-bar").style.width = "0%";
      $("job-error").hidden = true;
      return;
    }
    const status = job.status || "queued";
    badge.textContent = STATUS_CN[status] || status;
    badge.className = `badge ${status}`;

    const p = job.progress || {};
    if (status === "completed") {
      $("job-progress-text").textContent = `扫描完成：${p.frames_scanned || 0} 帧，${p.candidates_found || 0} 个候选`;
      $("job-progress-bar").style.width = "100%";
    } else if (status === "failed") {
      $("job-progress-text").textContent = `扫描失败：${p.message || job.error || "未知错误"}`;
      $("job-progress-bar").style.width = "100%";
    } else if (status === "scanning" || status === "queued") {
      const total = Number(p.inputs_total || 0);
      const done = Number(p.inputs_done || 0);
      const pct = total > 0 ? Math.min(99, Math.round((done / total) * 100)) : 8;
      $("job-progress-text").textContent =
        `${status === "queued" ? "等待开始" : "正在扫描"}：${done}/${total} 个输入` +
        `，已扫 ${p.frames_scanned || 0} 帧，找到 ${p.candidates_found || 0} 个候选` +
        (p.current_input ? `（${p.current_input}）` : "");
      $("job-progress-bar").style.width = `${pct}%`;
    } else {
      $("job-progress-text").textContent = `状态：${status}`;
    }
    const c = state.counts || {};
    $("job-counts").textContent =
      `共 ${c.total || 0} · 待审 ${c.pending || 0} · 保留 ${c.keep || 0} · 需放大 ${c.upscaled || 0}`;
    const err = $("job-error");
    if (job.error) { err.textContent = job.error; err.hidden = false; } else { err.hidden = true; }
  }

  function renderStats() {
    const c = state.counts || {};
    $("count-all").textContent = c.total || 0;
    $("count-pending").textContent = c.pending || 0;
    $("count-keep").textContent = c.keep || 0;
    $("count-delete").textContent = c.delete || 0;
    $("count-upscaled").textContent = c.upscaled || 0;
    document.querySelectorAll(".stat-chip").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.status === state.filterStatus);
    });

    const targets = Array.from(new Set(state.candidates.map((c) => c.target))).sort();
    const select = $("filter-target");
    const current = state.filterTarget;
    if (current !== "all" && !targets.includes(current)) state.filterTarget = "all";
    select.innerHTML = `<option value="all">全部部位</option>` + targets.map((t) =>
      `<option value="${esc(t)}">${esc(TARGET_CN[t] || t)} (${state.candidates.filter((c) => c.target === t).length})</option>`
    ).join("");
    select.value = state.filterTarget;
  }

  function renderCard(c) {
    const selected = state.selected.has(c.id);
    const status = c.status || "pending";
    const upTag = c.upscaled
      ? `<span class="mini-badge warn" title="源裁切尺寸小于目标分辨率，导出时会放大">需放大 ${c.native_width}×${c.native_height} → ${c.output_width}×${c.output_height}</span>`
      : `<span class="mini-badge ok">原生 ${c.native_width}×${c.native_height} → ${c.output_width}×${c.output_height}</span>`;
    const timeText = c.time_sec != null ? ` · ${Number(c.time_sec).toFixed(2)}s` : "";
    const search = `${c.source} · 第 ${c.frame_index} 帧${timeText}`;
    return `
      <article class="card ${selected ? "selected" : ""} ${esc(status)}" data-id="${esc(c.id)}">
        <div class="card-top">
          <label class="check" title="选择">
            <input type="checkbox" data-select ${selected ? "checked" : ""} aria-label="选择 ${esc(c.id)}">
          </label>
          <span class="status-pill ${esc(status)}">${esc(STATUS_CN[status] || status)}</span>
        </div>
        <button class="thumb" type="button" data-zoom title="查看原画面与裁剪范围">
          <img src="${mediaUrl(c, "preview")}" alt="${esc(c.id)} ${esc(c.target)} 预览" loading="lazy">
        </button>
        <div class="card-body">
          <div class="card-title">
            <span class="target-tag">${esc(TARGET_CN[c.target] || c.target)}</span>
            <span class="label-tag">${esc(c.label || "")}</span>
          </div>
          <div class="card-source" title="${esc(search)}">${esc(search)}</div>
          <div class="card-badges">
            ${upTag}
            <span class="mini-badge">分数 ${Number(c.score || 0).toFixed(3)}</span>
          </div>
        </div>
      </article>`;
  }

  function renderGrid() {
    const items = visibleCandidates();
    const grid = $("grid");
    if (!state.jobs.length && !state.job) {
      $("grid").innerHTML = "";
      $("empty-state").hidden = false;
      $("empty-state").querySelector("h2").textContent = "还没有扫描任务";
      return;
    }
    if (!items.length) {
      grid.innerHTML = "";
      $("empty-state").hidden = false;
      $("empty-state").querySelector("h2").textContent =
        state.candidates.length ? "当前筛选下没有候选" : "扫描完成，暂无匹配候选";
      return;
    }
    $("empty-state").hidden = true;
    grid.innerHTML = items.map(renderCard).join("");
    updateSelectionUi();
  }

  function updateSelectionUi() {
    const items = visibleCandidates();
    const count = state.selected.size;
    $("selection-count").textContent = `已选 ${count}`;
    const allVisibleSelected = items.length > 0 && items.every((c) => state.selected.has(c.id));
    $("btn-select-visible").textContent = allVisibleSelected ? "取消当前全选" : "全选当前";
    const disabled = count === 0;
    $("btn-keep").disabled = disabled;
    $("btn-delete").disabled = disabled;
    $("btn-reset-decision").disabled = disabled;
  }

  function updateCardStatusDom() {
    // Fast local update without reloading all images.
    for (const c of state.candidates) {
      const el = document.querySelector(`.card[data-id="${CSS.escape(c.id)}"]`);
      if (!el) continue;
      el.classList.toggle("keep", c.status === "keep");
      el.classList.toggle("delete", c.status === "delete");
      const pill = el.querySelector(".status-pill");
      if (pill) {
        pill.className = `status-pill ${c.status}`;
        pill.textContent = STATUS_CN[c.status] || c.status;
      }
    }
  }

  async function loadJobs(preferJobId = null) {
    const data = await api("/api/jobs");
    state.jobs = data.jobs || [];
    const select = $("job-select");
    select.innerHTML = state.jobs.map((j) => {
      const total = (j.counts && j.counts.total) || 0;
      return `<option value="${esc(j.id)}">${esc(j.id)} · ${esc(STATUS_CN[j.status] || j.status)} · ${total}</option>`;
    }).join("");
    if (!state.jobs.length) {
      state.jobId = null;
      state.job = null;
      state.candidates = [];
      state.counts = {};
      renderJobPanel();
      renderStats();
      renderGrid();
      return;
    }
    const urlJob = new URLSearchParams(location.search).get("job");
    const wanted = preferJobId || urlJob;
    const chosen = state.jobs.some((j) => j.id === wanted) ? wanted : state.jobs[0].id;
    select.value = chosen;
    await loadJob(chosen);
  }

  async function loadJob(jobId) {
    state.jobId = jobId;
    state.selected.clear();
    state.filterStatus = "all";
    state.filterTarget = "all";
    state.search = "";
    $("filter-search").value = "";
    const data = await api(`/api/jobs/${encodeURIComponent(jobId)}/candidates`);
    state.job = data.job;
    state.candidates = data.candidates || [];
    state.counts = data.counts || {};
    state.lastJobSignature = `${state.job.status}|${state.job.progress?.frames_scanned}|${state.job.progress?.candidates_found}`;
    renderJobPanel();
    renderStats();
    renderGrid();
    updateJobUrl(jobId);
  }

  async function reloadCandidates() {
    if (!state.jobId) return;
    const data = await api(`/api/jobs/${encodeURIComponent(state.jobId)}/candidates`);
    state.job = data.job;
    state.candidates = data.candidates || [];
    state.counts = data.counts || {};
    // Drop stale selection ids.
    const ids = new Set(state.candidates.map((c) => c.id));
    state.selected = new Set(Array.from(state.selected).filter((id) => ids.has(id)));
    renderJobPanel();
    renderStats();
    renderGrid();
  }

  function updateJobUrl(jobId) {
    const url = new URL(location.href);
    url.searchParams.set("job", jobId);
    history.replaceState(null, "", url);
  }

  async function poll() {
    if (!state.jobId || !state.job) return;
    const status = state.job.status;
    if (status !== "scanning" && status !== "queued") return;
    try {
      const job = await api(`/api/jobs/${encodeURIComponent(state.jobId)}`);
      const sig = `${job.status}|${job.progress?.frames_scanned}|${job.progress?.candidates_found}`;
      state.job = job;
      renderJobPanel();
      if (sig !== state.lastJobSignature) {
        state.lastJobSignature = sig;
        if (job.status === "completed" || job.status === "failed") {
          await reloadCandidates();
          await refreshJobOptions();
        }
      }
    } catch (err) {
      console.warn("poll failed", err);
    }
  }

  async function refreshJobOptions() {
    try {
      const data = await api("/api/jobs");
      state.jobs = data.jobs || [];
      const select = $("job-select");
      select.innerHTML = state.jobs.map((j) => {
        const total = (j.counts && j.counts.total) || 0;
        return `<option value="${esc(j.id)}">${esc(j.id)} · ${esc(STATUS_CN[j.status] || j.status)} · ${total}</option>`;
      }).join("");
      if (state.jobId) select.value = state.jobId;
    } catch (_) { /* non-fatal */ }
  }

  async function applyDecision(ids, status) {
    if (!state.jobId || !ids.length) return;
    try {
      await api(`/api/jobs/${encodeURIComponent(state.jobId)}/decisions`, {
        method: "POST",
        body: JSON.stringify({ ids, status }),
      });
      for (const c of state.candidates) {
        if (ids.includes(c.id)) c.status = status;
      }
      // Recompute counts locally then sync from server.
      state.selected.clear();
      const data = await api(`/api/jobs/${encodeURIComponent(state.jobId)}/candidates`);
      state.job = data.job;
      state.candidates = data.candidates || [];
      state.counts = data.counts || {};
      renderJobPanel();
      renderStats();
      renderGrid();
      toast(`已把 ${ids.length} 个候选设为「${STATUS_CN[status]}」`);
    } catch (err) {
      toast(`操作失败：${err.message}`, true);
    }
  }

  function selectedList() {
    return Array.from(state.selected);
  }

  function toggleSelection(id) {
    if (state.selected.has(id)) state.selected.delete(id); else state.selected.add(id);
    const el = document.querySelector(`.card[data-id="${CSS.escape(id)}"]`);
    if (el) {
      el.classList.toggle("selected", state.selected.has(id));
      const checkbox = el.querySelector("input[data-select]");
      if (checkbox) checkbox.checked = state.selected.has(id);
    }
    updateSelectionUi();
  }

  function selectVisibleToggle() {
    const items = visibleCandidates();
    const allSelected = items.length > 0 && items.every((c) => state.selected.has(c.id));
    if (allSelected) {
      items.forEach((c) => state.selected.delete(c.id));
    } else {
      items.forEach((c) => state.selected.add(c.id));
    }
    renderGrid();
  }

  function openLightbox(id) {
    const c = state.candidates.find((x) => x.id === id);
    if (!c) return;
    state.lightboxId = id;
    $("lb-preview").src = mediaUrl(c, "preview");
    $("lb-context").src = mediaUrl(c, "context");
    $("lb-title").textContent = `${c.id} · ${TARGET_CN[c.target] || c.target} / ${c.label || ""}`;
    const rows = [
      ["状态", STATUS_CN[c.status] || c.status],
      ["来源", c.source],
      ["帧 / 时间", `第 ${c.frame_index} 帧${c.time_sec != null ? ` · ${Number(c.time_sec).toFixed(3)}s` : ""}`],
      ["目标分辨率", `${c.output_width} × ${c.output_height}`],
      ["原生裁切尺寸", `${c.native_width} × ${c.native_height}${c.upscaled ? "（小于目标，导出时放大）" : ""}`],
      ["检测框 bbox", (c.bbox || []).map((v) => Number(v).toFixed(1)).join(", ")],
      ["裁切框 crop", (c.crop_box || []).join(", ")],
      ["置信度 / 清晰度 / 分数", `${Number(c.confidence).toFixed(3)} / ${Number(c.sharpness).toFixed(1)} / ${Number(c.score).toFixed(4)}`],
      ["标记", (c.flags || []).join(", ") || "—"],
      ["备注", c.note || "—"],
    ];
    $("lb-meta").innerHTML = rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("");
    $("lightbox").hidden = false;
  }

  function closeLightbox() {
    $("lightbox").hidden = true;
    state.lightboxId = null;
  }

  function openExport() {
    if (!state.jobId) { toast("还没有可导出的任务", true); return; }
    $("export-result").hidden = true;
    $("export-result").textContent = "";
    $("btn-export-confirm").disabled = false;
    $("export-modal").hidden = false;
  }

  async function confirmExport() {
    if (!state.jobId) return;
    const btn = $("btn-export-confirm");
    btn.disabled = true;
    const body = { native_only: $("export-native-only").checked };
    const outDir = $("export-out-dir").value.trim();
    if (outDir) body.out_dir = outDir;
    try {
      const result = await api(`/api/jobs/${encodeURIComponent(state.jobId)}/export`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      const resultEl = $("export-result");
      resultEl.textContent = JSON.stringify(result, null, 2);
      resultEl.hidden = false;
      toast(`导出完成：${result.exported} 张 PNG`);
    } catch (err) {
      toast(`导出失败：${err.message}`, true);
      btn.disabled = false;
    }
  }

  function bindEvents() {
    $("job-select").addEventListener("change", (e) => {
      if (e.target.value) loadJob(e.target.value).catch((err) => toast(err.message, true));
    });
    $("btn-refresh").addEventListener("click", () => {
      loadJobs(state.jobId).then(() => toast("已刷新")).catch((err) => toast(err.message, true));
    });
    $("btn-export-open").addEventListener("click", openExport);

    document.querySelectorAll(".stat-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.filterStatus = btn.dataset.status;
        renderStats();
        renderGrid();
      });
    });
    $("filter-target").addEventListener("change", (e) => {
      state.filterTarget = e.target.value;
      renderGrid();
    });
    let searchTimer = null;
    $("filter-search").addEventListener("input", (e) => {
      state.search = e.target.value;
      clearTimeout(searchTimer);
      searchTimer = setTimeout(renderGrid, 120);
    });

    $("btn-select-visible").addEventListener("click", selectVisibleToggle);
    $("btn-clear-selection").addEventListener("click", () => {
      state.selected.clear();
      renderGrid();
    });
    $("btn-keep").addEventListener("click", () => applyDecision(selectedList(), "keep"));
    $("btn-delete").addEventListener("click", () => applyDecision(selectedList(), "delete"));
    $("btn-reset-decision").addEventListener("click", () => applyDecision(selectedList(), "pending"));

    $("grid").addEventListener("click", (e) => {
      const card = e.target.closest(".card");
      if (!card) return;
      const id = card.dataset.id;
      if (e.target.closest("input[data-select]")) return; // change handler handles it
      if (e.target.closest("[data-zoom]")) {
        openLightbox(id);
        return;
      }
      toggleSelection(id);
    });
    $("grid").addEventListener("change", (e) => {
      if (!e.target.matches("input[data-select]")) return;
      const card = e.target.closest(".card");
      if (!card) return;
      const id = card.dataset.id;
      if (e.target.checked) state.selected.add(id); else state.selected.delete(id);
      card.classList.toggle("selected", state.selected.has(id));
      updateSelectionUi();
    });

    $("lightbox").addEventListener("click", (e) => {
      if (e.target.closest("[data-close]")) { closeLightbox(); return; }
      if (e.target.closest("#lb-keep")) applyDecision([state.lightboxId], "keep").then(closeLightbox);
      if (e.target.closest("#lb-delete")) applyDecision([state.lightboxId], "delete").then(closeLightbox);
      if (e.target.closest("#lb-pending")) applyDecision([state.lightboxId], "pending").then(closeLightbox);
    });
    $("export-modal").addEventListener("click", (e) => {
      if (e.target.closest("[data-close]")) $("export-modal").hidden = true;
    });
    $("btn-export-confirm").addEventListener("click", confirmExport);

    document.addEventListener("keydown", (e) => {
      const tag = (e.target && e.target.tagName) || "";
      const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
      if (e.key === "Escape") {
        if (!$("lightbox").hidden) closeLightbox();
        else if (!$("export-modal").hidden) $("export-modal").hidden = true;
        else if (!typing) { state.selected.clear(); renderGrid(); }
        return;
      }
      if (typing || !$("lightbox").hidden || !$("export-modal").hidden) return;
      const key = e.key.toLowerCase();
      if (key === "k" || key === "d" || key === "u") {
        if (!state.selected.size) return;
        e.preventDefault();
        applyDecision(selectedList(), key === "k" ? "keep" : key === "d" ? "delete" : "pending");
      } else if (key === "a") {
        e.preventDefault();
        selectVisibleToggle();
      }
    });
  }

  async function init() {
    bindEvents();
    try {
      await loadJobs();
    } catch (err) {
      toast(`加载失败：${err.message}`, true);
    }
    state.pollTimer = setInterval(poll, 1200);
  }

  init();
})();