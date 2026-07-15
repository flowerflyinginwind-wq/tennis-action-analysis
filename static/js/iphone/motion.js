import { FRAME_STRIDE, MAX_FRAMES, TARGET_WIDTH } from "./constants.js";

export function isIOS() {
  return (
    /iPad|iPhone|iPod/.test(navigator.userAgent) ||
    (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1)
  );
}

function waitEvent(target, name, timeoutMs = 12000) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      cleanup();
      reject(new Error("视频加载超时，请换一段较短的视频重试"));
    }, timeoutMs);
    const onOk = () => {
      cleanup();
      resolve();
    };
    const onErr = () => {
      cleanup();
      reject(new Error("无法打开视频，请使用相册中的 MP4/MOV"));
    };
    const cleanup = () => {
      clearTimeout(timer);
      target.removeEventListener(name, onOk);
      target.removeEventListener("error", onErr);
    };
    target.addEventListener(name, onOk, { once: true });
    target.addEventListener("error", onErr, { once: true });
  });
}

async function primeVideoDecode(video) {
  try {
    const playPromise = video.play();
    if (playPromise?.then) await playPromise;
  } catch {
    // iOS may block play(); seek can still work after metadata.
  }
  video.pause();
  await seek(video, 0);
}

function resizeToCanvas(video, canvas) {
  const vw = video.videoWidth;
  const vh = video.videoHeight;
  if (!vw || !vh) {
    throw new Error("视频画面尚未解码，请重新选择视频");
  }
  const scale = TARGET_WIDTH / vw;
  const w = TARGET_WIDTH;
  const h = Math.max(1, Math.round(vh * scale));
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(video, 0, 0, w, h);
  return ctx.getImageData(0, 0, w, h);
}

export function seek(video, time) {
  return new Promise((resolve, reject) => {
    const safeEnd = Number.isFinite(video.duration) && video.duration > 0 ? video.duration - 0.05 : 60;
    const target = Math.min(Math.max(time, 0), Math.max(safeEnd, 0));

    if (Math.abs(video.currentTime - target) < 0.02 && video.videoWidth > 0) {
      resolve();
      return;
    }

    const timeout = setTimeout(() => {
      cleanup();
      if (video.videoWidth > 0) resolve();
      else reject(new Error("视频定位超时，请尝试更短的视频或从相册重新选择"));
    }, isIOS() ? 10000 : 6000);

    const onError = () => {
      cleanup();
      reject(new Error("无法读取视频画面"));
    };
    const onSeeked = () => {
      cleanup();
      resolve();
    };
    const cleanup = () => {
      clearTimeout(timeout);
      video.removeEventListener("error", onError);
      video.removeEventListener("seeked", onSeeked);
    };

    video.addEventListener("error", onError, { once: true });
    video.addEventListener("seeked", onSeeked, { once: true });
    video.currentTime = target;
  });
}

export async function findMotionWindow(video, onProgress) {
  const duration = Number.isFinite(video.duration) && video.duration > 0 ? video.duration : 6;
  const maxScan = Math.min(duration, 12);
  const step = isIOS() ? 0.25 : 0.2;
  const canvas = document.createElement("canvas");
  let prev = null;
  const scores = [];
  const times = [];

  for (let t = 0; t < maxScan; t += step) {
    onProgress?.(`定位挥拍片段 ${Math.round((t / maxScan) * 100)}%`);
    await seek(video, t);
    const img = resizeToCanvas(video, canvas);
    if (prev) {
      let diff = 0;
      for (let i = 0; i < img.data.length; i += 4) {
        diff += Math.abs(img.data[i] - prev.data[i]);
      }
      scores.push(diff / (img.data.length / 4));
      times.push(t);
    }
    prev = img;
    if (isIOS()) await sleep(16);
  }

  if (!scores.length) {
    return { startSec: 0, endSec: Math.min(4, duration) };
  }

  let peakIdx = 0;
  for (let i = 1; i < scores.length; i += 1) {
    if (scores[i] > scores[peakIdx]) peakIdx = i;
  }
  const peak = times[peakIdx];
  return {
    startSec: Math.max(0, peak - 1),
    endSec: Math.min(duration, peak + 1.5),
  };
}

export async function sampleVideoFrames(video, startSec, endSec, onProgress) {
  const canvas = document.createElement("canvas");
  const frames = [];
  const step = FRAME_STRIDE / 30;

  for (let t = startSec; t < endSec && frames.length < MAX_FRAMES; t += step) {
    onProgress?.(`提取画面 ${frames.length + 1}/${MAX_FRAMES}`);
    await seek(video, t);
    resizeToCanvas(video, canvas);
    const copy = document.createElement("canvas");
    copy.width = canvas.width;
    copy.height = canvas.height;
    copy.getContext("2d").drawImage(canvas, 0, 0);
    frames.push({ canvas: copy, timeSec: t });
    if (isIOS()) await sleep(16);
  }
  return frames;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function loadVideoFile(file) {
  if (!file) {
    throw new Error("未选择视频");
  }

  const video = document.createElement("video");
  video.muted = true;
  video.playsInline = true;
  video.preload = "auto";
  video.setAttribute("playsinline", "");
  video.setAttribute("webkit-playsinline", "");

  const url = URL.createObjectURL(file);
  video.src = url;

  try {
    video.load();
    await waitEvent(video, "loadedmetadata");
    if (!video.videoWidth || !Number.isFinite(video.duration) || video.duration <= 0) {
      await primeVideoDecode(video);
    }
    if (!video.videoWidth) {
      await waitEvent(video, "loadeddata", 8000).catch(() => {});
    }
    if (!video.videoWidth) {
      throw new Error("无法解码视频画面。请在「设置→相机→格式」选「兼容性最佳」后重拍，或从相册选 MP4。");
    }
    return { video, url };
  } catch (err) {
    URL.revokeObjectURL(url);
    throw err;
  }
}
