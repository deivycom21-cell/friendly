import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api/client";
import CinematicBackground from "./components/CinematicBackground";
import ConnectionPill from "./components/ConnectionPill";
import HabitsPanel from "./components/HabitsPanel";
import HistoryList from "./components/HistoryList";
import NightEntry from "./components/NightEntry";
import PlanBoard from "./components/PlanBoard";
import ToastStack, { type ToastMsg } from "./components/ToastStack";
import type {
  AppStatus,
  Block,
  DaySummary,
  GenerateResult,
  HabitsOut,
  Plan,
} from "./types";

export default function App() {
  const [status, setStatus] = useState<AppStatus | null>(null);
  const [loadingStatus, setLoadingStatus] = useState(true);

  const [saving, setSaving] = useState(false);
  const [savedAt, setSavedAt] = useState<string | null>(null);

  const [plan, setPlan] = useState<Plan | null>(null);
  const [generating, setGenerating] = useState(false);
  const [loadingPlan, setLoadingPlan] = useState(false);
  const [ajuste, setAjuste] = useState("");
  const [modo, setModo] = useState<"modelo" | "fallback" | null>(null);
  const [detalle, setDetalle] = useState("");

  const [habits, setHabits] = useState<HabitsOut | null>(null);
  const [loadingHabits, setLoadingHabits] = useState(true);
  const [history, setHistory] = useState<DaySummary[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(true);

  const [toasts, setToasts] = useState<ToastMsg[]>([]);
  const toastId = useRef(0);

  const toast = useCallback((message: string, kind: ToastMsg["kind"] = "ok", title = "") => {
    const id = ++toastId.current;
    setToasts((t) => [...t, { id, title: title || (kind === "error" ? "Error" : "Friendly"), message, kind }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4600);
  }, []);

  const loadAll = useCallback(async () => {
    try {
      const [s, h, hist] = await Promise.all([
        api.status(),
        api.habits(),
        api.history(7),
      ]);
      setStatus(s);
      setHabits(h);
      setHistory(hist);
      try {
        // la fecha la manda el backend (zona horaria local del equipo)
        setPlan(await api.getPlan(s.tomorrow));
      } catch {
        setPlan(null);
      }
    } catch (e) {
      toast((e as Error).message, "error", "Backend");
    } finally {
      setLoadingStatus(false);
      setLoadingHabits(false);
      setLoadingHistory(false);
    }
  }, [toast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleSave(text: string, logros: string[], notas: string) {
    setSaving(true);
    try {
      await api.saveJournal({ reflection_text: text, logros, notas_manana: notas });
      setSavedAt(new Date().toLocaleTimeString("es-ES", { hour: "2-digit", minute: "2-digit" }));
      toast("Tu cierre de noche quedó guardado localmente.");
      setLoadingHistory(true);
      setHistory(await api.history(7));
    } catch (e) {
      toast((e as Error).message, "error", "No se pudo guardar");
    } finally {
      setSaving(false);
    }
  }

  async function handleGenerate() {
    setGenerating(true);
    setDetalle("");
    try {
      const res: GenerateResult = await api.generatePlan();
      setPlan(res.plan);
      setAjuste(res.ajuste_realista);
      setModo(res.modo);
      setDetalle(res.detalle);
      if (res.modo === "fallback") {
        toast("OpenRouter no respondió; se usó el plan de respaldo local.", "info", "Modo local");
      } else {
        toast(`Plan generado con ${res.plan.blocks.length} bloques.`, "ok", "¡Acción!");
      }
      setLoadingHistory(true);
      setHistory(await api.history(7));
      setHabits(await api.habits());
    } catch (e) {
      toast((e as Error).message, "error", "No se pudo generar");
    } finally {
      setGenerating(false);
    }
  }

  async function handleToggleDone(b: Block) {
    const next = !b.done;
    setPlan((p) =>
      p ? { ...p, blocks: p.blocks.map((x) => (x.id === b.id ? { ...x, done: next } : x)) } : p
    );
    try {
      await api.patchBlock(b.id, { done: next });
      if (next) toast(`“${b.activity}” completado.`, "ok", "Escena cumplida");
    } catch (e) {
      setPlan((p) =>
        p ? { ...p, blocks: p.blocks.map((x) => (x.id === b.id ? { ...x, done: !next } : x)) } : p
      );
      toast((e as Error).message, "error");
    }
  }

  async function handleEditBlock(b: Block, patch: Partial<Block>) {
    try {
      const updated = await api.patchBlock(b.id, patch);
      setPlan((p) =>
        p
          ? {
              ...p,
              blocks: p.blocks
                .map((x) => (x.id === b.id ? { ...x, ...updated, done: !!updated.done } : x))
                .sort((a, c) => a.start.localeCompare(c.start)),
            }
          : p
      );
      toast("Bloque actualizado.");
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  return (
    <>
      <CinematicBackground />

      <div className="shell">
        <header className="hero">
          <div className="hero__kicker">Una producción de tu yo del futuro</div>
          <h1 className="hero__title">FRIENDLY</h1>
          <p className="hero__subtitle">
            Planifica mañana cruzando tus últimos 7 días, Google Calendar, Notion y un cierre de noche.
          </p>
          <div className="hero__rule" />

          <div className="status-row">
            <ConnectionPill label="Google Calendar" status={status?.google_calendar} loading={loadingStatus} />
            <ConnectionPill label="Notion" status={status?.notion} loading={loadingStatus} />
            <ConnectionPill label="OpenRouter" status={status?.openrouter} loading={loadingStatus} />
            {status && (
              <span className="pill" title="Modelo configurado en el backend">
                <span className="pill__dot" style={{ background: "var(--violet)" }} />
                {status.model}
              </span>
            )}
          </div>
        </header>

        <main>
          <section className="act">
            <div className="act__header">
              <span className="act__number">ACTO I</span>
              <h2 className="act__title">El cierre de la noche</h2>
              <span className="act__hint">sin formularios eternos, solo escribe</span>
            </div>
            <NightEntry onSave={handleSave} saving={saving} savedAt={savedAt} />
          </section>

          <section className="act">
            <div className="act__header">
              <span className="act__number">ACTO II</span>
              <h2 className="act__title">Plan de mañana</h2>
              <span className="act__hint">huecos reales de Calendar + hábitos de Notion</span>
            </div>
            <PlanBoard
              plan={plan}
              loading={loadingPlan}
              generating={generating}
              ajuste={ajuste}
              modo={modo}
              detalle={detalle}
              onGenerate={handleGenerate}
              onToggleDone={handleToggleDone}
              onEditBlock={handleEditBlock}
            />
          </section>

          <section className="act">
            <div className="act__header">
              <span className="act__number">ACTO III</span>
              <h2 className="act__title">Hábitos &amp; archivo</h2>
              <span className="act__hint">Notion en vivo y tus días anteriores</span>
            </div>
            <div className="grid-2">
              <HistoryList days={history} loading={loadingHistory} />
              <HabitsPanel habits={habits} loading={loadingHabits} />
            </div>
          </section>
        </main>

        <footer className="footer">Friendly · grabado en local · tus datos nunca salen de tu máquina</footer>
      </div>

      <ToastStack toasts={toasts} />
    </>
  );
}
