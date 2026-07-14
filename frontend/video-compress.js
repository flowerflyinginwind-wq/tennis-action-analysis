/**
 * Client-side video compression before upload.
 * Skips WebM output because OpenCV on the server often cannot decode it.
 */

const COMPRESS_MIN_BYTES = 6 * 1024 * 1024;
const MAX_DURATION_SEC = 12;
const MAX_WIDTH = 640;
const TARGET_BITRATE = 900_000;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function pickMimeType() {
  const types = ["video/mp4", "video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"];
  return types.find((t) => MediaRecorder.isTypeSupported(t)) || "";
}

function loadVideoMeta(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const video = document.createElement("video");
    video.preload = "metadata";
    video.muted = true;
    video.playsInline = true;
    video.onloadedmetadata = () => {
      URL.revokeObjectURL(url);
      resolve({
        duration: Number.isFinite(video.duration) ? video.duration : 0,
        width: video.videoWidth || 0,
        height: video.videoHeight || 0,
      });
    };
    video.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("无法读取视频"));
    };
    video.src = url;
  });
}

function shouldCompress(file, meta) {
  if (file.size >= COMPRESS_MIN_BYTES) return true;
  if (meta.duration > MAX_DURATION_SEC + 2) return true;
  if (meta.width > MAX_WIDTH + 120) return true;
  return false;
}

async function verifyPlayable(file) {
  const url = URL.createObjectURL(file);
  try {
    const video = document.createElement("video");
    video.muted = true;
    video.playsInline = true;
    await new Promise((resolve, reject) => {
      video.onloadedmetadata = resolve;
      video.onerror = () => reject(new Error("invalid"));
      video.src = url;
    });
    return Number.isFinite(video.duration) && video.duration > 0.2;
  } catch {
    return false;
  } finally {
    URL.revokeObjectURL(url);
  }
}

async function compressVideo(file, onProgress) {
  const mimeType = pickMimeType();
  if (!mimeType || typeof MediaRecorder === "undefined") {
    return file;
  }

  // Browser MediaRecorder almost always outputs WebM; server OpenCV cannot read it reliably.
  if (!mimeType.includes("mp4")) {
    onProgress?.("当前环境无法生成兼容格式，将上传原视频");
    return file;
  }

  onProgress?.("正在压缩视频…");

  const url = URL.createObjectURL(file);
  const video = document.createElement("video");
  video.src = url;
  video.muted = true;
  video.playsInline = true;

  await new Promise((resolve, reject) => {
    video.onloadedmetadata = resolve;
    video.onerror = () => reject(new Error("视频加载失败"));
  });

  const duration = Math.min(video.duration || MAX_DURATION_SEC, MAX_DURATION_SEC);
  if (duration < 0.3) {
    URL.revokeObjectURL(url);
    return file;
  }

  const scale = video.videoWidth > MAX_WIDTH ? MAX_WIDTH / video.videoWidth : 1;
  const width = Math.max(2, Math.round(video.videoWidth * scale));
  const height = Math.max(2, Math.round(video.videoHeight * scale));

  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");

  const stream = canvas.captureStream(24);
  const recorder = new MediaRecorder(stream, {
    mimeType,
    videoBitsPerSecond: TARGET_BITRATE,
  });

  const chunks = [];
  recorder.ondataavailable = (e) => {
    if (e.data?.size) chunks.push(e.data);
  };

  const stopped = new Promise((resolve) => {
    recorder.onstop = resolve;
  });

  recorder.start(200);
  video.currentTime = 0;
  await video.play();

  const start = performance.now();
  while (video.currentTime < duration - 0.05 && !video.ended) {
    ctx.drawImage(video, 0, 0, width, height);
    const pct = Math.min(99, Math.round((video.currentTime / duration) * 100));
    onProgress?.(`压缩中 ${pct}%`);
    await sleep(40);
  }

  ctx.drawImage(video, 0, 0, width, height);
  video.pause();
  recorder.stop();
  await stopped;
  URL.revokeObjectURL(url);

  const blob = new Blob(chunks, { type: mimeType.split(";")[0] });
  if (!blob.size || blob.size >= file.size * 0.92) {
    return file;
  }

  const compressed = new File(
    [blob],
    `${(file.name || "video").replace(/\.[^.]+$/, "")}-compressed.mp4`,
    { type: "video/mp4", lastModified: Date.now() }
  );

  if (!(await verifyPlayable(compressed))) {
    return file;
  }

  onProgress?.(
    `压缩完成：${(file.size / 1048576).toFixed(1)}MB → ${(compressed.size / 1048576).toFixed(1)}MB · ${((performance.now() - start) / 1000).toFixed(1)}s`
  );

  return compressed;
}

async function compressVideoIfNeeded(file, onProgress) {
  if (!file) return file;
  try {
    const meta = await loadVideoMeta(file);
    if (!shouldCompress(file, meta)) {
      return file;
    }
    return await compressVideo(file, onProgress);
  } catch {
    onProgress?.("压缩失败，将上传原视频");
    return file;
  }
}

window.compressVideoIfNeeded = compressVideoIfNeeded;
