const videoInput = document.getElementById("videoInput");
const analyzeBtn = document.getElementById("analyzeBtn");
const scanBtn = document.getElementById("scanBtn");
const segmentPanel = document.getElementById("segmentPanel");
const segmentList = document.getElementById("segmentList");
const progress = document.getElementById("progress");
const progressText = document.getElementById("progressText");
const errorBox = document.getElementById("errorBox");
const errorMessage = document.getElementById("errorMessage");
const errorHint = document.getElementById("errorHint");
const report = document.getElementById("report");
const historyList = document.getElementById("historyList");
const clearHistoryBtn = document.getElementById("clearHistoryBtn");
const chatForm = document.getElementById("chatForm");
const chatInput = document.getElementById("chatInput");
const chatAnswer = document.getElementById("chatAnswer");
const strokeTypeSelect = document.getElementById("strokeType");
const backhandStyleSelect = document.getElementById("backhandStyle");
const backhandStyleWrap = document.getElementById("backhandStyleWrap");
const guideForehand = document.getElementById("guideForehand");
const guideBackhand = document.getElementById("guideBackhand");
const guideServe = document.getElementById("guideServe");
const copyReportBtn = document.getElementById("copyReportBtn");
const exportImageBtn = document.getElementById("exportImageBtn");
const shareToast = document.getElementById("shareToast");
const videoMeta = document.getElementById("videoMeta");
const offlineBanner = document.getElementById("offlineBanner");
const offlineStatusText = document.getElementById("offlineStatusText");

let selectedFile = null;
let currentJobId = null;
let lastReportData = null;
let currentScanId = null;
let scanSegments = [];
let selectedSegmentIndex = null;
let preparedUploadFile = null;

const STAGE_LABELS = {
  queued: "排队中",
  perception: "提取骨架",
  classifier: "识别动作",
  biomechanics: "计算指标",
  reliability: "评估可信度",
  diagnostician: "诊断问题",
  coach: "生成建议",
  keyframes: "生成关键帧",
  done: "完成",
};

const STROKE_LABELS = {
  forehand: "正手",
  backhand: "反手",
  serve: "发球",
  unknown: "未知",
};

const KEYFRAME_LABELS = {
  prep: "准备",
  contact: "击球",
  follow_through: "随挥",
};

let trendStrokeFilter = "all";
let serverOnline = false;
let offlineCapable = false;

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}

window.addEventListener("online", () => refreshOfflineStatus());
window.addEventListener("offline", () => refreshOfflineStatus());

function setOfflineBanner(message, level = "ready") {
  if (!offlineBanner) return;
  offlineBanner.textContent = message;
  offlineBanner.classList.remove("hidden", "offline-banner--ready", "offline-banner--warn", "offline-banner--error");
  offlineBanner.classList.add(`offline-banner--${level}`);
}

function hideOfflineBanner() {
  offlineBanner?.classList.add("hidden");
}

function updateActionButtons() {
  const canAnalyze = Boolean(selectedFile) && serverOnline;
  analyzeBtn.disabled = !canAnalyze;
  scanBtn.disabled = !canAnalyze;
}

async function refreshOfflineStatus() {
  try {
    const resp = await fetch("/api/offline/status", { cache: "no-store" });
    if (!resp.ok) throw new Error("status unavailable");
    const data = await resp.json();
    serverOnline = true;
    offlineCapable = Boolean(data.offline_capable);

    const notes = (data.notes || []).join(" ");
    if (offlineStatusText) {
      offlineStatusText.textContent = notes || "离线状态未知";
    }

    if (data.offline_capable) {
      const netHint = navigator.onLine ? "已连接本机服务" : "离线模式（无需互联网）";
      setOfflineBanner(`${netHint} · 骨架模型已就绪`, "ready");
    } else {
      setOfflineBanner("需联网下载骨架模型一次，请运行 backend\\scripts\\download_models.py", "warn");
    }
  } catch {
    serverOnline = false;
    offlineCapable = false;
    if (offlineStatusText) {
      offlineStatusText.textContent = "未连接分析服务。请先在本机运行 backend\\start.ps1。";
    }
    setOfflineBanner("未连接分析服务 — 请运行 backend\\start.ps1 后刷新页面", "error");
  } finally {
    updateActionButtons();
  }
}

function updateGuide() {
  const stroke = strokeTypeSelect?.value || "forehand";
  guideForehand?.classList.toggle("hidden", stroke !== "forehand");
  guideBackhand?.classList.toggle("hidden", stroke !== "backhand");
  guideServe?.classList.toggle("hidden", stroke !== "serve");
  backhandStyleWrap?.classList.toggle("hidden", stroke !== "backhand");
}

document.getElementById("trendTabs")?.addEventListener("click", (e) => {
  const btn = e.target.closest(".trend-tab");
  if (!btn) return;
  document.querySelectorAll(".trend-tab").forEach((el) => el.classList.remove("active"));
  btn.classList.add("active");
  trendStrokeFilter = btn.dataset.stroke || "all";
  loadTrends();
});

strokeTypeSelect?.addEventListener("change", updateGuide);
updateGuide();

copyReportBtn?.addEventListener("click", () => copyReport());
shareReportBtn?.addEventListener("click", () => shareReport());
exportImageBtn?.addEventListener("click", () => exportReportImage());
clearHistoryBtn?.addEventListener("click", () => clearAllHistory());

function bindOptionalForm(form, handler) {
  if (form) form.addEventListener("submit", handler);
}

videoInput.addEventListener("change", async () => {
  selectedFile = videoInput.files?.[0] || null;
  currentScanId = null;
  scanSegments = [];
  selectedSegmentIndex = null;
  preparedUploadFile = null;
  resetSegmentPanel();
  updateActionButtons();
  await updateVideoMeta(selectedFile);
});

scanBtn?.addEventListener("click", () => runSegmentScan());

function resetSegmentPanel() {
  segmentPanel?.classList.add("hidden");
  if (segmentList) segmentList.innerHTML = "";
}

function renderSegmentList(segments) {
  if (!segmentList || !segmentPanel) return;
  segmentList.innerHTML = "";
  segments.forEach((segment) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "segment-item";
    if (selectedSegmentIndex === segment.index) {
      btn.classList.add("selected");
    }
    btn.innerHTML = `
      <span class="segment-item-main">
        <span class="segment-item-title">片段 ${segment.index + 1} · ${segment.stroke_label}</span>
        <span class="segment-item-meta">${segment.start_sec.toFixed(1)}s – ${segment.end_sec.toFixed(1)}s</span>
      </span>
      <span class="segment-confidence">${Math.round(segment.confidence * 100)}%</span>
    `;
    btn.addEventListener("click", () => selectSegment(segment));
    segmentList.appendChild(btn);
  });
  segmentPanel.classList.remove("hidden");
}

function selectSegment(segment) {
  selectedSegmentIndex = segment.index;
  if (strokeTypeSelect) {
    strokeTypeSelect.value = segment.suggested_stroke || "forehand";
    updateGuide();
  }
  renderSegmentList(scanSegments);
  analyzeBtn.textContent = "分析选中片段";
  updateActionButtons();
}

async function prepareUploadFile() {
  if (preparedUploadFile) return preparedUploadFile;
  let uploadFile = selectedFile;
  if (typeof window.compressVideoIfNeeded === "function") {
    uploadFile = await window.compressVideoIfNeeded(selectedFile, (msg) => {
      progressText.textContent = msg;
    });
    if (uploadFile !== selectedFile) {
      await updateVideoMeta(uploadFile);
    }
  }
  preparedUploadFile = uploadFile;
  return uploadFile;
}

async function runSegmentScan() {
  if (!selectedFile) return;

  hideError();
  resetSegmentPanel();
  currentScanId = null;
  scanSegments = [];
  selectedSegmentIndex = null;
  progress.classList.remove("hidden");
  progressText.textContent = "检测动作片段中...";
  analyzeBtn.disabled = true;
  scanBtn.disabled = true;

  try {
    const uploadFile = await prepareUploadFile();
    const formData = new FormData();
    formData.append("video", uploadFile);
    formData.append("dominant_hand", document.getElementById("dominantHand").value);

    const resp = await fetch("/api/video/scan", {
      method: "POST",
      body: formData,
    });

    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.detail || "动作检测失败");
    }

    const data = await resp.json();
    currentScanId = data.scan_id;
    scanSegments = data.segments || [];

    if (!scanSegments.length) {
      throw new Error("未检测到明显挥拍动作，请尝试缩短视频或提高画面对比度");
    }

    if (scanSegments.length === 1) {
      selectSegment(scanSegments[0]);
      showShareToast("检测到 1 个动作片段，可直接分析");
    } else {
      renderSegmentList(scanSegments);
      showShareToast(`检测到 ${scanSegments.length} 个动作片段，请选择其一`);
      analyzeBtn.textContent = "请先选择片段";
      analyzeBtn.disabled = true;
    }
  } catch (err) {
    showError(err.message || "动作检测失败");
  } finally {
    progress.classList.add("hidden");
    scanBtn.disabled = !serverOnline || !selectedFile;
    if (selectedSegmentIndex != null) {
      analyzeBtn.textContent = "分析选中片段";
      analyzeBtn.disabled = !serverOnline || !selectedFile;
    } else if (scanSegments.length > 1) {
      analyzeBtn.textContent = "请先选择片段";
      analyzeBtn.disabled = true;
    } else {
      updateActionButtons();
      if (!selectedSegmentIndex) analyzeBtn.textContent = "开始分析";
    }
  }
}

async function readVideoDuration(file) {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const video = document.createElement("video");
    video.preload = "metadata";
    video.onloadedmetadata = () => {
      URL.revokeObjectURL(url);
      resolve(Number.isFinite(video.duration) ? video.duration : 0);
    };
    video.onerror = () => {
      URL.revokeObjectURL(url);
      resolve(0);
    };
    video.src = url;
  });
}

async function updateVideoMeta(file) {
  if (!videoMeta) return;
  if (!file) {
    videoMeta.classList.add("hidden");
    videoMeta.textContent = "";
    return;
  }
  const duration = await readVideoDuration(file);
  const sizeMb = (file.size / (1024 * 1024)).toFixed(1);
  const durText = duration > 0 ? `${duration.toFixed(1)} 秒` : "未知时长";
  let hint = `已选择：${durText} · ${sizeMb} MB`;
  let warn = false;
  if (duration > 15) {
    hint += " · 建议缩短至 10 秒内";
    warn = true;
  }
  if (file.size > 20 * 1024 * 1024) {
    hint += " · 文件较大，上传可能较慢";
    warn = true;
  }
  videoMeta.textContent = hint;
  videoMeta.classList.remove("hidden");
  videoMeta.classList.toggle("warn", warn);
}

analyzeBtn.addEventListener("click", async () => {
  if (!selectedFile) return;
  if (currentScanId && selectedSegmentIndex == null) {
    showError("请先选择一个动作片段，或跳过检测直接分析整段视频");
    return;
  }

  hideError();
  report.classList.add("hidden");
  chatAnswer.classList.add("hidden");
  currentJobId = null;
  progress.classList.remove("hidden");
  progressText.textContent = "上传中...";
  analyzeBtn.disabled = true;
  scanBtn.disabled = true;

  try {
    const formData = new FormData();
    formData.append("dominant_hand", document.getElementById("dominantHand").value);
    formData.append("skill_level", document.getElementById("skillLevel").value);
    formData.append("stroke_type", strokeTypeSelect?.value || "forehand");
    formData.append("backhand_style", backhandStyleSelect?.value || "one_handed");

    if (currentScanId != null && selectedSegmentIndex != null) {
      formData.append("scan_id", currentScanId);
      formData.append("segment_index", String(selectedSegmentIndex));
    } else {
      const uploadFile = await prepareUploadFile();
      formData.append("video", uploadFile);
    }

    const createResp = await fetch("/api/analyze", {
      method: "POST",
      body: formData,
    });

    if (!createResp.ok) {
      const err = await createResp.json().catch(() => ({}));
      throw new Error(err.detail || "上传失败");
    }

    const { job_id } = await createResp.json();
    currentJobId = job_id;
    progressText.textContent = "分析中，请稍候...";

    const result = await pollJob(job_id);
    if (result.status === "failed") {
      throw new Error(result.error || "分析失败");
    }

    renderReport(result);
    await loadHistory();
    if (result.stroke && result.stroke !== "unknown") {
      trendStrokeFilter = result.stroke;
      document.querySelectorAll(".trend-tab").forEach((el) => {
        el.classList.toggle("active", el.dataset.stroke === trendStrokeFilter);
      });
    }
    await loadTrends();
  } catch (err) {
    showError(err.message || "发生未知错误");
  } finally {
    progress.classList.add("hidden");
    updateActionButtons();
    if (selectedSegmentIndex != null) {
      analyzeBtn.textContent = "分析选中片段";
    } else {
      analyzeBtn.textContent = "开始分析";
    }
  }
});

bindOptionalForm(chatForm, async (e) => {
  e.preventDefault();
  if (!currentJobId || !chatInput?.value.trim()) return;

  chatAnswer?.classList.remove("hidden");
  if (chatAnswer) chatAnswer.textContent = "思考中...";

  try {
    const body = new FormData();
    body.append("question", chatInput.value.trim());
    const resp = await fetch(`/api/analyze/${currentJobId}/ask`, {
      method: "POST",
      body,
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "提问失败");
    if (chatAnswer) chatAnswer.textContent = data.answer;
    if (chatInput) chatInput.value = "";
  } catch (err) {
    if (chatAnswer) chatAnswer.textContent = err.message || "无法回答";
  }
});

async function pollJob(jobId, attempts = 240) {
  for (let i = 0; i < attempts; i += 1) {
    const resp = await fetch(`/api/analyze/${jobId}`);
    if (!resp.ok) throw new Error("无法获取分析结果");
    const data = await resp.json();
    const stageLabel = STAGE_LABELS[data.stage] || data.stage || "处理中";
    progressText.textContent = `分析中：${stageLabel}（${i + 1}s）`;
    if (data.status === "completed" || data.status === "failed") {
      return data;
    }
    await sleep(1000);
  }
  throw new Error("分析超时（超过 4 分钟），请尝试缩短视频至 10 秒以内后重试");
}

function renderReport(data) {
  report.classList.remove("hidden");
  currentJobId = data.job_id || currentJobId;
  lastReportData = data;

  const warningsBox = document.getElementById("warningsBox");
  warningsBox.innerHTML = "";
  const warnings = data.warnings || [];
  if (warnings.length) {
    warningsBox.classList.remove("hidden");
    warnings.forEach((w) => {
      const p = document.createElement("p");
      p.textContent = w;
      warningsBox.appendChild(p);
    });
  } else {
    warningsBox.classList.add("hidden");
  }

  const coaching = data.coaching || {};
  document.getElementById("scoreValue").textContent = coaching.score ?? "--";

  const reliabilityEl = document.getElementById("reliabilityText");
  if (data.reliability) {
    const pct = Math.round(data.reliability.score * 100);
    reliabilityEl.textContent = `分析可信度 ${pct}% · 机位 ${formatCamera(data.reliability.camera_angle)}`;
    reliabilityEl.classList.remove("hidden");
    if (data.reliability.score < 0.55) {
      reliabilityEl.classList.add("reliability--low");
    } else {
      reliabilityEl.classList.remove("reliability--low");
    }
  } else {
    reliabilityEl.classList.add("hidden");
  }

  document.getElementById("summaryText").textContent = coaching.summary || "";
  document.getElementById("metaText").textContent =
    `处理耗时 ${data.processing_time_sec ?? "-"} 秒 · 击球类型 ${formatStrokeDetail(data)}`;

  const tipsList = document.getElementById("tipsList");
  tipsList.innerHTML = "";
  (coaching.top3_tips || []).forEach((tip, idx) => {
    const div = document.createElement("div");
    div.className = "tip-item";
    div.textContent = `${idx + 1}. ${tip.tip}`;
    tipsList.appendChild(div);
  });

  const keyFrames = document.getElementById("keyFrames");
  keyFrames.innerHTML = "";
  (data.key_frame_images || []).forEach((item) => {
    const figure = document.createElement("figure");
    const img = document.createElement("img");
    img.src = `data:image/jpeg;base64,${item.image_base64}`;
    img.alt = item.label;
    const cap = document.createElement("figcaption");
    cap.textContent = `${KEYFRAME_LABELS[item.label] || item.label} · 帧 ${item.frame_index}`;
    figure.appendChild(img);
    figure.appendChild(cap);
    keyFrames.appendChild(figure);
  });

  const drill = coaching.recommended_drill || {};
  document.getElementById("drillName").textContent = drill.name || "";
  const drillSteps = document.getElementById("drillSteps");
  drillSteps.innerHTML = "";
  (drill.steps || []).forEach((step) => {
    const li = document.createElement("li");
    li.textContent = step;
    drillSteps.appendChild(li);
  });

  const metricsList = document.getElementById("metricsList");
  metricsList.innerHTML = "";
  (data.issues || []).forEach((issue) => {
    const div = document.createElement("div");
    div.className = "metric-item";
    div.innerHTML = `<span>${issue.id}</span><span>${issue.evidence}</span>`;
    metricsList.appendChild(div);
  });

  if (!(data.issues || []).length) {
    const div = document.createElement("div");
    div.className = "metric-item";
    div.innerHTML = "<span>状态</span><span>未检测到明显问题</span>";
    metricsList.appendChild(div);
  }

  renderMetricBars(data);
}

async function renderMetricBars(data) {
  const container = document.getElementById("metricBars");
  if (!container) return;
  container.innerHTML = "";

  if (!data.metrics) {
    container.innerHTML = "<p class='meta'>暂无指标数据</p>";
    return;
  }

  const stroke = data.stroke && data.stroke !== "unknown" ? data.stroke : (strokeTypeSelect?.value || "forehand");
  const skill = data.skill_level || document.getElementById("skillLevel")?.value || "beginner";
  const bh = data.backhand_style || backhandStyleSelect?.value || "one_handed";
  let catalogUrl = `/api/metrics/catalog?stroke=${encodeURIComponent(stroke)}&skill_level=${encodeURIComponent(skill)}`;
  if (stroke === "backhand" && bh === "two_handed") {
    catalogUrl += `&backhand_style=two_handed`;
  }
  const resp = await fetch(catalogUrl);
  if (!resp.ok) {
    container.innerHTML = "<p class='meta'>无法加载指标参考</p>";
    return;
  }
  const catalog = await resp.json();

  catalog.metrics.forEach((spec) => {
    const raw = data.metrics[spec.key];
    if (raw == null) return;

    let value = raw;
    if (spec.scale === "divide_90") {
      value = raw / 90;
    } else if (spec.key === "contact_point_forward" && catalog.backhand_style === "two_handed") {
      value = raw + 0.55;
    }

    const ideal = spec.ideal || 1;
    const min = spec.min ?? 0;
    const minDisplay = spec.key === "contact_point_forward" && catalog.backhand_style === "two_handed"
      ? min + 0.55
      : min;
    const fillPct = Math.max(4, Math.min(100, (value / ideal) * 100));
    let status = "ok";
    if (value < min) status = "bad";
    else if (value < ideal * 0.92) status = "warn";

    const unit = spec.unit || "";
    const display = Number.isInteger(value) ? String(value) : value.toFixed(2);

    const row = document.createElement("div");
    row.className = "metric-bar-row";
    row.innerHTML = `
      <div class="metric-bar-head">
        <span>${spec.label}</span>
        <span>${display}${unit} <span class="meta">(≥${Number.isInteger(minDisplay) ? minDisplay : minDisplay.toFixed(2)}${unit})</span></span>
      </div>
      <div class="metric-bar-track">
        <div class="metric-bar-fill ${status}" style="width:${fillPct}%"></div>
      </div>
    `;
    container.appendChild(row);
  });
}

function formatStroke(stroke) {
  return STROKE_LABELS[stroke] || stroke || "未知";
}

function formatStrokeDetail(data) {
  if (data?.stroke === "backhand" && data?.backhand_style === "two_handed") {
    return "双手反手";
  }
  return formatStroke(data?.stroke);
}

function buildReportText(data) {
  const coaching = data.coaching || {};
  const lines = [
    `AI 网球教练 · ${formatStrokeDetail(data)}分析报告`,
    `综合得分：${coaching.score ?? "--"}`,
    "",
    coaching.summary || "",
    "",
    "改进建议：",
  ];
  (coaching.top3_tips || []).forEach((tip, idx) => {
    lines.push(`${idx + 1}. ${tip.tip}`);
  });
  const drill = coaching.recommended_drill || {};
  if (drill.name) {
    lines.push("", `推荐练习：${drill.name}`);
    (drill.steps || []).forEach((step, idx) => {
      lines.push(`${idx + 1}) ${step}`);
    });
  }
  if (data.reliability) {
    lines.push("", `分析可信度：${Math.round(data.reliability.score * 100)}%`);
  }
  return lines.join("\n");
}

function showShareToast(message) {
  if (!shareToast) return;
  shareToast.textContent = message;
  shareToast.classList.remove("hidden");
  setTimeout(() => shareToast.classList.add("hidden"), 2500);
}

async function copyReport() {
  if (!lastReportData) return;
  const text = buildReportText(lastReportData);
  try {
    await navigator.clipboard.writeText(text);
    showShareToast("报告已复制到剪贴板");
  } catch {
    showShareToast("复制失败，请手动选择文本");
  }
}

async function shareReport() {
  if (!lastReportData) return;
  const text = buildReportText(lastReportData);
  const title = `网球${formatStroke(lastReportData.stroke)}分析`;
  if (navigator.share) {
    try {
      await navigator.share({ title, text });
      return;
    } catch (err) {
      if (err?.name === "AbortError") return;
    }
  }
  await copyReport();
}

async function waitForImages(container) {
  const imgs = [...container.querySelectorAll("img")];
  await Promise.all(
    imgs.map(
      (img) =>
        img.complete
          ? Promise.resolve()
          : new Promise((resolve) => {
              img.onload = resolve;
              img.onerror = resolve;
            })
    )
  );
}

async function exportReportImage() {
  const target = document.getElementById("reportExport");
  if (!target || !lastReportData) return;

  if (typeof html2canvas !== "function") {
    showShareToast("当前浏览器不支持导出长图");
    return;
  }

  try {
    showShareToast("正在生成长图…");
    await waitForImages(target);
    const canvas = await html2canvas(target, {
      backgroundColor: "#0f1419",
      scale: Math.min(2, window.devicePixelRatio || 1.5),
      useCORS: true,
    });

    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png", 0.92));
    if (!blob) throw new Error("生成失败");

    const fileName = `tennis-${formatStroke(lastReportData.stroke)}-${Date.now()}.png`;
    if (navigator.share && navigator.canShare?.({ files: [new File([blob], fileName, { type: "image/png" })] })) {
      const file = new File([blob], fileName, { type: "image/png" });
      await navigator.share({ title: "网球分析报告", files: [file] });
      showShareToast("长图已分享");
      return;
    }

    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = fileName;
    link.click();
    URL.revokeObjectURL(link.href);
    showShareToast("长图已保存");
  } catch (err) {
    if (err?.name !== "AbortError") {
      showShareToast(err.message || "导出失败");
    }
  }
}

function formatCamera(angle) {
  const map = { side: "正侧方", oblique: "斜侧", front_back: "正前/后方", unknown: "未知" };
  return map[angle] || angle;
}

async function loadHistory() {
  const resp = await fetch("/api/history?limit=10");
  if (!resp.ok) return;
  const items = await resp.json();
  historyList.innerHTML = "";
  clearHistoryBtn?.classList.toggle("hidden", !items.length);
  if (!items.length) {
    historyList.innerHTML = "<p class='meta'>暂无历史记录</p>";
    return;
  }
  items.forEach((item) => {
    const div = document.createElement("div");
    div.className = "history-item";
    if (item.job_id === currentJobId) div.classList.add("active");

    const main = document.createElement("div");
    main.innerHTML = `<span>${new Date(item.created_at).toLocaleString()} · ${formatStroke(item.stroke)}</span><span>得分 ${item.score ?? "-"} · 髋旋转 ${item.hip_rotation_deg ?? "-"}°</span>`;
    main.addEventListener("click", () => loadHistoryReport(item.job_id));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "history-delete";
    delBtn.title = "删除此记录";
    delBtn.textContent = "删除";
    delBtn.setAttribute("aria-label", "删除此记录");
    delBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      deleteHistory(item.job_id);
    });

    div.appendChild(main);
    div.appendChild(delBtn);
    historyList.appendChild(div);
  });
}

async function deleteHistory(jobId) {
  if (!confirm("确定删除这条分析记录？")) return;
  try {
    const resp = await fetch(`/api/history/${jobId}`, { method: "DELETE" });
    if (!resp.ok) throw new Error("删除失败");
    if (currentJobId === jobId) {
      report.classList.add("hidden");
      lastReportData = null;
      currentJobId = null;
    }
    showShareToast("已删除该记录");
    await loadHistory();
    await loadTrends();
  } catch (err) {
    showError(err.message || "删除失败");
  }
}

async function clearAllHistory() {
  if (!confirm("确定清空全部历史记录？此操作不可恢复。")) return;
  try {
    const resp = await fetch("/api/history", { method: "DELETE" });
    if (!resp.ok) throw new Error("清空失败");
    report?.classList.add("hidden");
    lastReportData = null;
    currentJobId = null;
    chatAnswer?.classList.add("hidden");
    showShareToast("历史记录已清空");
    await loadHistory();
    await loadTrends();
  } catch (err) {
    showError(err.message || "清空失败");
  }
}

async function loadHistoryReport(jobId) {
  try {
    const resp = await fetch(`/api/history/${jobId}`);
    if (!resp.ok) throw new Error("无法加载历史报告");
    const data = await resp.json();
    currentJobId = jobId;
    hideError();
    chatAnswer?.classList.add("hidden");
    renderReport(data);
    await loadHistory();
    if (data.stroke && data.stroke !== "unknown") {
      trendStrokeFilter = data.stroke;
      document.querySelectorAll(".trend-tab").forEach((el) => {
        el.classList.toggle("active", el.dataset.stroke === trendStrokeFilter);
      });
    }
    await loadTrends();
    report.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    showError(err.message || "加载失败");
  }
}

async function loadTrends() {
  const query = trendStrokeFilter && trendStrokeFilter !== "all"
    ? `?limit=10&stroke=${encodeURIComponent(trendStrokeFilter)}`
    : "?limit=10";
  const resp = await fetch(`/api/history/trends${query}`);
  if (!resp.ok) return;
  const data = await resp.json();
  renderTrends(data);
  if (lastReportData?.stroke) {
    const matchStroke = trendStrokeFilter === "all" || lastReportData.stroke === trendStrokeFilter;
    if (matchStroke) {
      renderProgressDelta(data);
      return;
    }
  }
  document.getElementById("progressDelta")?.classList.add("hidden");
}

function renderProgressDelta(trendsData) {
  const el = document.getElementById("progressDelta");
  if (!trendsData || trendsData.sessions < 2) {
    el.classList.add("hidden");
    return;
  }
  const parts = [];
  if (trendsData.score_delta != null) {
    const sign = trendsData.score_delta >= 0 ? "+" : "";
    parts.push(`得分 ${sign}${trendsData.score_delta}`);
  }
  if (trendsData.hip_rotation_delta != null) {
    const sign = trendsData.hip_rotation_delta >= 0 ? "+" : "";
    parts.push(`髋旋转 ${sign}${trendsData.hip_rotation_delta}°`);
  }
  if (!parts.length) {
    el.classList.add("hidden");
    return;
  }
  el.textContent = `较上次：${parts.join(" · ")}`;
  el.classList.remove("hidden", "negative");
  if ((trendsData.score_delta ?? 0) < 0) el.classList.add("negative");
}

function renderTrends(data) {
  const summary = document.getElementById("trendSummary");
  const charts = document.getElementById("trendCharts");
  const strokeLabel = data.stroke && data.stroke !== "all"
    ? formatStroke(data.stroke)
    : "全部";
  if (!data.points || data.points.length < 2) {
    summary.textContent = `「${strokeLabel}」完成至少 2 次分析后显示趋势`;
    charts.classList.add("hidden");
    return;
  }
  summary.textContent = `「${strokeLabel}」共 ${data.sessions} 次分析`;
  charts.classList.remove("hidden");
  renderBarChart("scoreTrend", data.points, (p) => p.score, 100);
  renderBarChart("hipTrend", data.points, (p) => p.hip_rotation_deg, 90);
}

function renderBarChart(containerId, points, getValue, maxScale) {
  const container = document.getElementById(containerId);
  container.innerHTML = "";
  points.forEach((point, idx) => {
    const value = getValue(point);
    const pct = value != null ? Math.min(100, (value / maxScale) * 100) : 0;
    const wrap = document.createElement("div");
    wrap.className = "trend-bar-wrap";
    const bar = document.createElement("div");
    bar.className = "trend-bar";
    bar.style.height = `${Math.max(Math.round(pct * 0.9), 4)}px`;
    bar.title = value != null ? String(value) : "-";
    const label = document.createElement("span");
    label.className = "trend-bar-label";
    const d = new Date(point.created_at);
    label.textContent = `${d.getMonth() + 1}/${d.getDate()}`;
    wrap.appendChild(bar);
    wrap.appendChild(label);
    container.appendChild(wrap);
  });
}

function formatErrorMessage(message) {
  const text = message || "发生未知错误";
  if (/readable frames|无法从视频中读取|WebM/i.test(text)) {
    return {
      message: "无法从视频中读取画面。请上传 MP4/MOV 格式的侧拍练习视频。",
      hint: "建议：5–10 秒、全身入镜、光线充足；若刚压缩过，请直接上传原始视频。",
    };
  }
  if (/open video|无法打开/i.test(text)) {
    return {
      message: "无法打开视频文件，请换用 MP4 或 MOV 格式。",
      hint: "iPhone 用户可在「设置 → 相机 → 格式」中选择「兼容性最佳」。",
    };
  }
  if (/quality|质量|人体/i.test(text)) {
    return {
      message: text,
      hint: "请确保球员全身在画面中，使用正侧方 90° 机位重新拍摄。",
    };
  }
  if (/识别|unknown/i.test(text)) {
    return {
      message: text,
      hint: "请对照拍摄指引，确认分析类型与视频内容一致后重试。",
    };
  }

  return { message: text, hint: "" };
}

function showError(message) {
  const { message: msg, hint } = formatErrorMessage(message);
  if (errorMessage) errorMessage.textContent = msg;
  if (errorHint) {
    errorHint.textContent = hint || "";
    errorHint.classList.toggle("hidden", !hint);
  }
  errorBox?.classList.remove("hidden");
  report?.classList.add("hidden");
  errorBox?.scrollIntoView({ behavior: "smooth", block: "center" });
}

function hideError() {
  errorBox?.classList.add("hidden");
  if (errorMessage) errorMessage.textContent = "";
  if (errorHint) {
    errorHint.textContent = "";
    errorHint.classList.add("hidden");
  }
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

loadHistory();
loadTrends();
refreshOfflineStatus();
setInterval(refreshOfflineStatus, 30000);
