import { FilesetResolver, PoseLandmarker } from "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14";
import { MODEL_URL, WASM_BASE } from "./constants.js";
import { findMotionWindow, isIOS, loadVideoFile, sampleVideoFrames, sleep } from "./motion.js";

let nextTimestampBlock = 0;
const TIMESTAMP_BLOCK = 120000;

function landmarksFromResult(result) {
  if (!result?.landmarks?.[0]) return null;
  return result.landmarks[0].map((lm) => ({
    x: lm.x,
    y: lm.y,
    z: lm.z ?? 0,
    visibility: lm.visibility ?? 1,
  }));
}

export async function createPoseLandmarker(onProgress) {
  onProgress?.("加载 MediaPipe 模型（首次需联网）…");
  const vision = await FilesetResolver.forVisionTasks(WASM_BASE);
  const options = {
    runningMode: "VIDEO",
    numPoses: 1,
    minPoseDetectionConfidence: 0.5,
    minPosePresenceConfidence: 0.5,
    minTrackingConfidence: 0.5,
  };

  // iOS Safari: CPU 模式更稳定
  const delegates = isIOS() ? ["CPU"] : ["GPU", "CPU"];

  let lastError = null;
  for (const delegate of delegates) {
    try {
      onProgress?.(delegate === "CPU" ? "使用 CPU 模式加载模型…" : "加载模型…");
      return await PoseLandmarker.createFromOptions(vision, {
        ...options,
        baseOptions: { modelAssetPath: MODEL_URL, delegate },
      });
    } catch (err) {
      lastError = err;
    }
  }
  throw lastError || new Error("无法加载姿态模型，请联网后刷新重试");
}

export async function extractPoseSequence(file, landmarker, onProgress) {
  const { video, url } = await loadVideoFile(file);
  try {
    const window = await findMotionWindow(video, onProgress);
    const samples = await sampleVideoFrames(video, window.startSec, window.endSec, onProgress);
    if (!samples.length) {
      throw new Error("视频中未检测到可用画面");
    }

    const frames = [];
    let timestampMs = nextTimestampBlock + 1;
    const stepMs = 33 * 4;

    for (let i = 0; i < samples.length; i += 1) {
      onProgress?.(`识别骨架 ${i + 1}/${samples.length}`);
      const result = landmarker.detectForVideo(samples[i].canvas, timestampMs);
      timestampMs += stepMs;
      const landmarks = landmarksFromResult(result);
      if (landmarks) {
        frames.push({ frameIndex: i, timestampMs, landmarks });
      }
      if (isIOS()) await sleep(8);
    }

    nextTimestampBlock += TIMESTAMP_BLOCK;

    if (frames.length < 5) {
      throw new Error("人体检测不足，请全身入镜、正侧方 90° 拍摄，背景尽量简洁");
    }

    return {
      frames,
      fps: 30 / 4,
      width: samples[0].canvas.width,
      height: samples[0].canvas.height,
      frameStride: 4,
    };
  } finally {
    URL.revokeObjectURL(url);
    video.removeAttribute("src");
    video.load();
  }
}
