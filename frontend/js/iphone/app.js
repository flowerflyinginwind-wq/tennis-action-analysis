import { analyzeForehandOnDevice, preloadEngine } from "./pipeline.js";
import { clearHistory, listHistory, saveResult } from "./storage.js";

const videoInput = document.getElementById("videoInput");
const analyzeBtn = document.getElementById("analyzeBtn");
const progress = document.getElementById("progress");
const progressText = document.getElementById("progressText");
const errorBox = document.getElementById("errorBox");
const errorMessage = document.getElementById("errorMessage");
const report = document.getElementById("report");
const engineStatus = document.getElementById("engineStatus");
const videoMeta = document.getElementById("videoMeta");
const historyList = document.getElementById("historyList");
const clearHistoryBtn = document.getElementById("clearHistoryBtn");

let selectedFile = null;
let engineReady = false;

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw-iphone.js").catch(() => {});
}

function showError(msg) {
  errorMessage.textContent = msg;
  errorBox.classList.remove("hidden");
  report.classList.add("hidden");
}

function hideError() {
  errorBox.classList.add("hidden");
}

function setProgress(text) {
  progress.classList.remove("hidden");
  progressText.textContent = text;
}

function renderReport(data) {
  report.classList.remove("hidden");
  document.getElementById("scoreValue").textContent = data.coaching.score ?? "--";
  document.getElementById("summaryText").textContent = data.coaching.summary ?? "";

  const rel = document.getElementById("reliabilityText");
  if (data.reliability) {
    rel.textContent = `可信度 ${Math.round(data.reliability.score * 100)}% · 机位 ${data.reliability.camera_angle}`;
    rel.classList.remove("hidden");
  }

  document.getElementById("metaText").textContent =
    `本机分析 · 髋旋转 ${data.metrics.hip_rotation_deg}° · 识别置信 ${Math.round(data.confidence * 100)}%`;

  const tipsList = document.getElementById("tipsList");
  tipsList.innerHTML = "";
  (data.coaching.top3_tips || []).forEach((tip, idx) => {
    const div = document.createElement("div");
    div.className = "tip-item";
    div.textContent = `${idx + 1}. ${tip.tip}`;
    tipsList.appendChild(div);
  });

  const drill = data.coaching.recommended_drill || {};
  document.getElementById("drillName").textContent = drill.name || "";
  const drillSteps = document.getElementById("drillSteps");
  drillSteps.innerHTML = "";
  (drill.steps || []).forEach((step) => {
    const li = document.createElement("li");
    li.textContent = step;
    drillSteps.appendChild(li);
  });

  const issuesList = document.getElementById("issuesList");
  issuesList.innerHTML = "";
  if (!(data.issues || []).length) {
    issuesList.innerHTML = "<p class='meta'>未检测到明显问题</p>";
  } else {
    data.issues.forEach((issue) => {
      const div = document.createElement("div");
      div.className = "metric-item";
      div.innerHTML = `<span>${issue.id}</span><span>${issue.evidence}</span>`;
      issuesList.appendChild(div);
    });
  }
}

function renderHistory() {
  const items = listHistory();
  historyList.innerHTML = "";
  clearHistoryBtn.classList.toggle("hidden", !items.length);
  if (!items.length) {
    historyList.innerHTML = "<p class='meta'>暂无记录</p>";
    return;
  }
  items.forEach((item) => {
    const div = document.createElement("div");
    div.className = "history-item";
    div.innerHTML = `<span>${new Date(item.at).toLocaleString()} · 正手</span><span>得分 ${item.score ?? "-"} · 髋 ${item.hip ?? "-"}°</span>`;
    div.addEventListener("click", () => {
      hideError();
      renderReport(item.payload);
      report.scrollIntoView({ behavior: "smooth" });
    });
    historyList.appendChild(div);
  });
}

videoInput.addEventListener("change", () => {
  selectedFile = videoInput.files?.[0] || null;
  analyzeBtn.disabled = !selectedFile || !engineReady;
  if (selectedFile && videoMeta) {
    videoMeta.textContent = `已选择：${(selectedFile.size / (1024 * 1024)).toFixed(1)} MB`;
    videoMeta.classList.remove("hidden");
  }
});

analyzeBtn.addEventListener("click", async () => {
  if (!selectedFile || !engineReady) return;
  hideError();
  report.classList.add("hidden");
  analyzeBtn.disabled = true;
  setProgress("准备中…");

  const started = performance.now();
  try {
    const result = await analyzeForehandOnDevice(
      selectedFile,
      {
        hand: document.getElementById("dominantHand").value,
        skillLevel: document.getElementById("skillLevel").value,
      },
      setProgress
    );
    result.processing_time_sec = Math.round((performance.now() - started) / 1000);
    saveResult(result);
    renderReport(result);
    renderHistory();
  } catch (err) {
    showError(err.message || "分析失败");
  } finally {
    progress.classList.add("hidden");
    analyzeBtn.disabled = !selectedFile || !engineReady;
  }
});

clearHistoryBtn?.addEventListener("click", () => {
  if (!confirm("清空本机历史？")) return;
  clearHistory();
  renderHistory();
});

preloadEngine((msg) => {
  if (engineStatus) engineStatus.textContent = msg;
})
  .then(() => {
    engineReady = true;
    if (engineStatus) {
      engineStatus.textContent = navigator.onLine
        ? "本机分析引擎已就绪"
        : "本机分析引擎已就绪（离线模式）";
      engineStatus.classList.add("ready");
    }
    analyzeBtn.disabled = !selectedFile;
  })
  .catch(() => {
    if (engineStatus) {
      engineStatus.textContent = "引擎加载失败，请联网后刷新页面重试";
      engineStatus.classList.add("warn");
    }
  });

renderHistory();
