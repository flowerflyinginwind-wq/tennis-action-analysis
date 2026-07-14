import { FRAME_STRIDE, MAX_FRAMES, TARGET_WIDTH } from "./constants.js";

function resizeToCanvas(video, canvas) {
  const scale = TARGET_WIDTH / video.videoWidth;
  const w = TARGET_WIDTH;
  const h = Math.max(1, Math.round(video.videoHeight * scale));
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(video, 0, 0, w, h);
  return ctx.getImageData(0, 0, w, h);
}

function seek(video, time) {
  return new Promise((resolve, reject) => {
    const onError = () => reject(new Error("无法读取视频画面"));
    video.addEventListener("error", onError, { once: true });
    video.addEventListener(
      "seeked",
      () => {
        video.removeEventListener("error", onError);
        resolve();
      },
      { once: true }
    );
    video.currentTime = Math.min(Math.max(time, 0), Math.max(video.duration - 0.05, 0));
  });
}

export async function findMotionWindow(video, onProgress) {
  const duration = video.duration || 6;
  const maxScan = Math.min(duration, 12);
  const step = 0.2;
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
    onProgress?.(`提取骨架 ${frames.length + 1}/${MAX_FRAMES}`);
    await seek(video, t);
    resizeToCanvas(video, canvas);
    const copy = document.createElement("canvas");
    copy.width = canvas.width;
    copy.height = canvas.height;
    copy.getContext("2d").drawImage(canvas, 0, 0);
    frames.push({ canvas: copy, timeSec: t });
  }
  return frames;
}

export async function loadVideoFile(file) {
  const video = document.createElement("video");
  video.muted = true;
  video.playsInline = true;
  video.setAttribute("playsinline", "");
  video.setAttribute("webkit-playsinline", "");
  const url = URL.createObjectURL(file);
  video.src = url;
  await new Promise((resolve, reject) => {
    video.onloadedmetadata = resolve;
    video.onerror = () => reject(new Error("无法打开视频，请使用 iPhone 拍摄的 MP4/MOV"));
  });
  return { video, url };
}
