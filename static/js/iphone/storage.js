function newId() {
  if (crypto?.randomUUID) return crypto.randomUUID();
  return `id-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

const KEY = "tennis-iphone-history";

export function saveResult(result) {
  const items = listHistory();
  items.unshift({
    id: newId(),
    at: result.at,
    score: result.coaching?.score,
    hip: result.metrics?.hip_rotation_deg,
    summary: result.coaching?.summary,
    payload: result,
  });
  localStorage.setItem(KEY, JSON.stringify(items.slice(0, 15)));
}

export function listHistory() {
  try {
    return JSON.parse(localStorage.getItem(KEY) || "[]");
  } catch {
    return [];
  }
}

export function clearHistory() {
  localStorage.removeItem(KEY);
}
