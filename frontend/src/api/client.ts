import type {
  AppStatus,
  Block,
  DaySummary,
  GenerateResult,
  HabitsOut,
  JournalIn,
  JournalOut,
  Plan,
  Task,
} from "../types";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  // Vacío en desarrollo (usa el proxy de Vite). En producción apunta al
  // backend desplegado en Vercel vía VITE_API_BASE_URL.
  const base = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, "") ?? "";
  const res = await fetch(base + path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = `Error ${res.status}`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
      else if (Array.isArray(body?.detail))
        detail = body.detail.map((d: { msg?: string }) => d.msg ?? "").join(", ");
    } catch {
      /* cuerpo no JSON */
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  status: () => request<AppStatus>("/api/status"),
  saveJournal: (entry: JournalIn) =>
    request<JournalOut>("/api/journal", {
      method: "POST",
      body: JSON.stringify(entry),
    }),
  generatePlan: (reflection_text?: string) =>
    request<GenerateResult>("/api/plan/generate", {
      method: "POST",
      body: JSON.stringify({ reflection_text: reflection_text ?? null }),
    }),
  getPlan: (date: string) => request<Plan>(`/api/plan/${date}`),
  patchBlock: (id: number, patch: Partial<Block>) =>
    request<Block>(`/api/plan/blocks/${id}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  history: (limit = 7) => request<DaySummary[]>(`/api/history?limit=${limit}`),
  habits: () => request<HabitsOut>("/api/habits"),
  tasks: () => request<Task[]>("/api/tasks"),
};

export function friendlyDate(iso: string): string {
  try {
    const d = new Date(iso + "T12:00:00");
    return d.toLocaleDateString("es-ES", {
      weekday: "long",
      day: "numeric",
      month: "long",
    });
  } catch {
    return iso;
  }
}

export function shortDate(iso: string): string {
  try {
    const d = new Date(iso + "T12:00:00");
    return d.toLocaleDateString("es-ES", { day: "2-digit", month: "short" });
  } catch {
    return iso;
  }
}
