import {
  assessReliability,
  computeMetrics,
  findContactFrame,
  forehandPhases,
  isForehandLike,
  wristSpeedSeries,
} from "./analysis.js";
import { buildCoaching, diagnose } from "./coach.js";
import { createPoseLandmarker, extractPoseSequence } from "./pose-engine.js";

let landmarkerPromise = null;

export function preloadEngine(onProgress) {
  if (!landmarkerPromise) {
    landmarkerPromise = createPoseLandmarker(onProgress);
  }
  return landmarkerPromise;
}

export async function analyzeForehandOnDevice(file, { hand = "right", skillLevel = "beginner" }, onProgress) {
  const landmarker = await preloadEngine(onProgress);
  onProgress?.("读取视频…");
  const sequence = await extractPoseSequence(file, landmarker, onProgress);

  const speeds = wristSpeedSeries(sequence, hand);
  const contact = findContactFrame(speeds);
  const phases = forehandPhases(contact, sequence.frames.length);
  const { ok, confidence } = isForehandLike(sequence, contact, hand);
  const peak = Math.max(...speeds, 0);

  if (!ok && !(peak > 0.02 && contact > 0)) {
    throw new Error("未能识别为正手挥拍，请使用正侧方角度重新录制");
  }

  const metrics = computeMetrics(sequence, phases, hand);
  const reliability = assessReliability(metrics, sequence, phases);
  const issues = diagnose(metrics, phases, skillLevel);
  const coaching = buildCoaching(issues, reliability);

  return {
    stroke: "forehand",
    confidence: Math.max(confidence, ok ? confidence : 0.5),
    metrics,
    issues,
    coaching,
    reliability,
    phases,
    processed_on: "iphone",
    at: new Date().toISOString(),
  };
}
