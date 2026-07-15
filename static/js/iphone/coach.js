const BENCHMARKS = {
  beginner: {
    hip_rotation_deg: { min: 35 },
    contact_point_forward: { min: 0 },
    follow_through_height: { min: 0.65 },
    weight_transfer_score: { min: 0.35 },
    stance_width_ratio: { min: 0.9 },
    wrist_speed_peak: { min: 0.08 },
  },
  intermediate: {
    hip_rotation_deg: { min: 45 },
    contact_point_forward: { min: 0.05 },
    follow_through_height: { min: 0.75 },
    weight_transfer_score: { min: 0.45 },
    stance_width_ratio: { min: 1.0 },
    wrist_speed_peak: { min: 0.12 },
  },
};

const TIPS = {
  late_contact: "击球点偏后，尝试在身前更远处击球。",
  insufficient_unit_turn: "转体不充分，先转肩再转髋，用躯干带动挥拍。",
  low_follow_through: "随挥过低，挥拍后让球拍抬至对侧肩膀上方。",
  no_weight_transfer: "重心没有前移，击球时把重量转移到前脚。",
  narrow_stance: "准备站位偏窄，双脚略宽于肩。",
  arm_only_swing: "髋部参与不足，避免只用手臂发力。",
};

const DRILLS = {
  late_contact: {
    name: "身前击球点练习",
    steps: ["在身前地面放毛巾作标记。", "慢速挥拍让击球点落在毛巾前方。", "逐渐提速，连续 20 次。"],
  },
  insufficient_unit_turn: {
    name: "肩髋分离转体练习",
    steps: ["侧身站立扶墙保持平衡。", "先转肩再转髋。", "无球空挥 15 次后加入慢速击球。"],
  },
  low_follow_through: {
    name: "高随挥过肩练习",
    steps: ["对墙慢速击球。", "球拍必须停在对侧肩膀上方。", "完成 15 次合格随挥。"],
  },
  no_weight_transfer: {
    name: "前脚重心转移练习",
    steps: ["准备时重心在后脚。", "挥拍时转移到前脚。", "慢速重复 20 次。"],
  },
  narrow_stance: {
    name: "宽站位准备练习",
    steps: ["双脚略宽于肩，膝盖微屈。", "保持宽度完成引拍。", "连续 10 次正手。"],
  },
  arm_only_swing: {
    name: "髋部主导发力练习",
    steps: ["限制手臂单独发力。", "先转髋再带动手臂。", "慢速空挥 15 次。"],
  },
};

export function diagnose(metrics, phases, skillLevel) {
  const bench = BENCHMARKS[skillLevel] || BENCHMARKS.beginner;
  const issues = [];

  if (metrics.contact_point_forward < bench.contact_point_forward.min) {
    issues.push({ id: "late_contact", evidence: `击球点偏后（${metrics.contact_point_forward}）` });
  }
  if (metrics.hip_rotation_deg < bench.hip_rotation_deg.min) {
    issues.push({ id: "insufficient_unit_turn", evidence: `髋旋转不足（${metrics.hip_rotation_deg}°）` });
  }
  if (metrics.follow_through_height < bench.follow_through_height.min) {
    issues.push({ id: "low_follow_through", evidence: `随挥偏低（${metrics.follow_through_height}）` });
  }
  if (metrics.weight_transfer_score < bench.weight_transfer_score.min) {
    issues.push({ id: "no_weight_transfer", evidence: `重心前移不足（${metrics.weight_transfer_score}）` });
  }
  if (metrics.stance_width_ratio < bench.stance_width_ratio.min) {
    issues.push({ id: "narrow_stance", evidence: `站位偏窄（${metrics.stance_width_ratio}）` });
  }
  if (
    metrics.hip_rotation_deg < bench.hip_rotation_deg.min * 0.85 &&
    metrics.wrist_speed_peak >= bench.wrist_speed_peak.min
  ) {
    issues.push({ id: "arm_only_swing", evidence: "手腕速度尚可但髋部参与不足。" });
  }
  return issues;
}

export function buildCoaching(issues, reliability) {
  let score = Math.max(40, 100 - issues.length * 12);
  if (reliability.score < 0.55) score = Math.min(score, 75);

  const top = issues.slice(0, 3);
  const tips = top.length
    ? top.map((issue) => ({ issue_id: issue.id, tip: TIPS[issue.id] || issue.evidence }))
    : [{ issue_id: "good_form", tip: "整体动作较稳定，可继续巩固击球点与转体节奏。" }];

  const primary = top[0]?.id || "insufficient_unit_turn";
  const drill = DRILLS[primary] || DRILLS.insufficient_unit_turn;
  let summary = issues.length ? "正手动作存在可改进点，建议优先关注排名最高的问题。" : "正手动作基础良好，可继续巩固关键技术要点。";
  if (reliability.score < 0.55) {
    summary = `（机位导致部分指标可信度较低）${summary}`;
  }

  return { score, summary, top3_tips: tips, recommended_drill: drill };
}
