import { LM } from "./constants.js";

function hipLineAngle(frame) {
  const lm = frame.landmarks;
  return (Math.atan2(lm[LM.RIGHT_HIP].y - lm[LM.LEFT_HIP].y, lm[LM.RIGHT_HIP].x - lm[LM.LEFT_HIP].x) * 180) / Math.PI;
}

function shoulderLineAngle(frame) {
  const lm = frame.landmarks;
  return (
    (Math.atan2(lm[LM.RIGHT_SHOULDER].y - lm[LM.LEFT_SHOULDER].y, lm[LM.RIGHT_SHOULDER].x - lm[LM.LEFT_SHOULDER].x) * 180) /
    Math.PI
  );
}

function wristIdx(hand) {
  return hand === "left" ? LM.LEFT_WRIST : LM.RIGHT_WRIST;
}

function hipCenter(frame) {
  const lm = frame.landmarks;
  return [(lm[LM.LEFT_HIP].x + lm[LM.RIGHT_HIP].x) / 2, (lm[LM.LEFT_HIP].y + lm[LM.RIGHT_HIP].y) / 2];
}

function wristSpeedSeries(sequence, hand) {
  const speeds = [0];
  let prev = sequence.frames[0].landmarks[wristIdx(hand)];
  for (let i = 1; i < sequence.frames.length; i += 1) {
    const curr = sequence.frames[i].landmarks[wristIdx(hand)];
    speeds.push(Math.hypot(curr.x - prev.x, curr.y - prev.y));
    prev = curr;
  }
  return speeds;
}

export function findContactFrame(speeds) {
  const start = Math.min(5, speeds.length - 1);
  let peak = start;
  for (let i = start; i < speeds.length; i += 1) {
    if (speeds[i] > speeds[peak]) peak = i;
  }
  return peak;
}

export function forehandPhases(contact, total) {
  return {
    prep: Math.max(0, contact - Math.floor(total * 0.35)),
    backswing: Math.max(0, contact - Math.floor(total * 0.15)),
    contact,
    follow_through: Math.min(total - 1, contact + Math.floor(total * 0.2)),
  };
}

export function isForehandLike(sequence, contact, hand) {
  if (contact <= 0 || contact >= sequence.frames.length - 1) return { ok: false, confidence: 0 };
  const prep = sequence.frames[Math.max(0, contact - 10)];
  const contactFrame = sequence.frames[contact];
  const hipDelta = Math.abs(hipLineAngle(contactFrame) - hipLineAngle(prep));
  const shoulderDelta = Math.abs(shoulderLineAngle(contactFrame) - shoulderLineAngle(prep));
  const wrist = wristIdx(hand);
  const wristXMove = contactFrame.landmarks[wrist].x - prep.landmarks[wrist].x;
  const speeds = wristSpeedSeries(sequence, hand);
  const peakSpeed = Math.max(...speeds, 0);

  let score = 0;
  if (hipDelta > 4) score += 0.3;
  if (shoulderDelta > 6) score += 0.3;
  if (Math.abs(wristXMove) > 0.015) score += 0.25;
  if (peakSpeed > 0.01) score += 0.15;
  return { ok: score >= 0.45, confidence: Math.min(score, 1) };
}

export function computeMetrics(sequence, phases, hand) {
  const prepFrame = sequence.frames[phases.prep];
  const contactFrame = sequence.frames[phases.contact];
  const followFrame = sequence.frames[phases.follow_through];
  const wrist = wristIdx(hand);

  let hipRotation = Math.abs(hipLineAngle(contactFrame) - hipLineAngle(prepFrame));
  if (hipRotation > 180) hipRotation = 360 - hipRotation;
  let shoulderTurn = Math.abs(shoulderLineAngle(contactFrame) - shoulderLineAngle(prepFrame));
  if (shoulderTurn > 180) shoulderTurn = 360 - shoulderTurn;

  const unitTurn = Math.min(1, (hipRotation / 60 + shoulderTurn / 90) / 2);
  const [hipX] = hipCenter(contactFrame);
  const contactForward = contactFrame.landmarks[wrist].x - hipX;

  const noseY = contactFrame.landmarks[LM.NOSE].y;
  const ankleY = (contactFrame.landmarks[LM.LEFT_ANKLE].y + contactFrame.landmarks[LM.RIGHT_ANKLE].y) / 2;
  const heightEst = Math.max(ankleY - noseY, 0.1);
  const contactHeight = (ankleY - contactFrame.landmarks[wrist].y) / heightEst;
  const followHeight = (ankleY - followFrame.landmarks[wrist].y) / heightEst;

  const [prepHipX] = hipCenter(prepFrame);
  const [contactHipX] = hipCenter(contactFrame);
  const weightTransfer = Math.max(0, Math.min(1, (contactHipX - prepHipX) * 4 + 0.5));
  const stanceWidth = Math.abs(contactFrame.landmarks[LM.RIGHT_ANKLE].x - contactFrame.landmarks[LM.LEFT_ANKLE].x);
  const speeds = wristSpeedSeries(sequence, hand);

  return {
    hip_rotation_deg: Math.round(hipRotation * 100) / 100,
    shoulder_turn_deg: Math.round(shoulderTurn * 100) / 100,
    unit_turn_score: Math.round(unitTurn * 1000) / 1000,
    contact_point_forward: Math.round(contactForward * 1000) / 1000,
    contact_height_ratio: Math.round(contactHeight * 1000) / 1000,
    follow_through_height: Math.round(followHeight * 1000) / 1000,
    weight_transfer_score: Math.round(weightTransfer * 1000) / 1000,
    stance_width_ratio: Math.round(stanceWidth * 3 * 1000) / 1000,
    wrist_speed_peak: Math.round(Math.max(...speeds, 0) * 1000) / 1000,
  };
}

export function assessReliability(metrics, sequence, phases) {
  const lm = sequence.frames[phases.contact].landmarks;
  const shoulderW = Math.abs(lm[LM.RIGHT_SHOULDER].x - lm[LM.LEFT_SHOULDER].x);
  const ankleY = (lm[LM.LEFT_ANKLE].y + lm[LM.RIGHT_ANKLE].y) / 2;
  const bodyH = Math.max(ankleY - lm[LM.NOSE].y, 0.1);
  const aspect = shoulderW / bodyH;
  const warnings = [];
  let score = 1;
  let cameraAngle = "side";

  if (aspect < 0.12) {
    cameraAngle = "front_back";
    score -= 0.35;
    warnings.push("肩宽过窄，疑似正前/后方机位，转体数据不可信。");
  } else if (aspect < 0.2) {
    cameraAngle = "oblique";
    score -= 0.15;
    warnings.push("机位偏斜，建议使用正侧方 90° 重拍。");
  }

  if (metrics.hip_rotation_deg < 10 && metrics.shoulder_turn_deg < 15 && metrics.wrist_speed_peak > 0.02) {
    score -= 0.35;
    warnings.push("转体测得偏低但挥拍速度正常，常见于非侧拍视频。");
  }

  score = Math.max(0, Math.min(1, score));
  return { score: Math.round(score * 100) / 100, camera_angle: cameraAngle, warnings };
}
