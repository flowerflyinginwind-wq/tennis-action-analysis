import { FilesetResolver, PoseLandmarker } from "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14";
import { MODEL_URL, WASM_BASE } from "./constants.js";
import { findMotionWindow, loadVideoFile, sampleVideoFrames } from "./motion.js";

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

  try {
    return await PoseLandmarker.createFromOptions(vision, {
      ...options,
      baseOptions: { modelAssetPath: MODEL_URL, delegate: "GPU" },
    });
  } catch {
    onProgress?.("GPU 不可用，切换 CPU 模式…");
    return PoseLandmarker.createFromOptions(vision, {
      ...options,
      baseOptions: { modelAssetPath: MODEL_URL, delegate: "CPU" },
    });
  }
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
    let timestampMs = 0;
    const stepMs = 33 * 4;

    for (let i = 0; i < samples.length; i += 1) {
      onProgress?.(`识别骨架 ${i + 1}/${samples.length}`);
      const result = landmarker.detectForVideo(samples[i].canvas, timestampMs);
      timestampMs += stepMs;
      const landmarks = landmarksFromResult(result);
      if (landmarks) {
        frames.push({ frameIndex: i, timestampMs, landmarks });
      }
    }

    if (frames.length < 5) {
      throw new Error("人体检测不足，请确保全身入镜并使用正侧方拍摄");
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
  }
}
