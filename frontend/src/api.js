const base = location.port === "5173" ? "http://127.0.0.1:8091" : location.origin;
export async function api(path, body, method = body ? "POST" : "GET") {
  const form = body instanceof FormData;
  let r;
  try {
    r = await fetch(base + path, {
      method,
      headers: form || !body ? {} : { "Content-Type": "application/json" },
      body: form ? body : JSON.stringify(body),
    });
  } catch {
    throw Error(
      "Cannot reach FastAPI at " + base +
        ". Check saved interviews before resending a reply.",
    );
  }
  const data = await r.json().catch(() => null);
  if (!r.ok)
    throw Error(
      Array.isArray(data?.detail)
        ? data.detail.map((x) => x.msg).join(" · ")
        : data?.detail || "Request failed (" + r.status + ").",
    );
  return data;
}
export function download(data, name) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  link.download = name + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
export const getReport = (id) =>
  api("/interview/report?session_id=" + encodeURIComponent(id));
export const getState = (item) =>
  api(
    (item.co ? "/copilot/state" : "/interview/question") +
      "?session_id=" +
      encodeURIComponent(item.id),
  );
export const modeName = (co) => (co ? "Copilot" : "AI-only");
export function historyItems() {
  try {
    return JSON.parse(localStorage.getItem("cadence.v1") || "[]");
  } catch {
    return [];
  }
}
