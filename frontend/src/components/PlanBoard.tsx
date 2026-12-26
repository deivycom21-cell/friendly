import { useState } from "react";
import type { Block, Plan } from "../types";
import { friendlyDate } from "../api/client";

interface Props {
  plan: Plan | null;
  loading: boolean;
  generating: boolean;
  ajuste: string;
  modo: "modelo" | "fallback" | null;
  detalle: string;
  onGenerate: () => void;
  onToggleDone: (block: Block) => void;
  onEditBlock: (block: Block, patch: Partial<Block>) => void;
}

export default function PlanBoard({
  plan,
  loading,
  generating,
  ajuste,
  modo,
  detalle,
  onGenerate,
  onToggleDone,
  onEditBlock,
}: Props) {
  const [editingId, setEditingId] = useState<number | null>(null);
  const [draft, setDraft] = useState<Partial<Block>>({});

  const done = plan?.blocks.filter((b) => b.done).length ?? 0;
  const total = plan?.blocks.length ?? 0;
  const pct = total ? Math.round((done / total) * 100) : 0;

  function startEdit(b: Block) {
    setEditingId(b.id);
    setDraft({ start: b.start, end: b.end, activity: b.activity, priority: b.priority });
  }

  async function saveEdit(b: Block) {
    await onEditBlock(b, draft);
    setEditingId(null);
  }

  return (
    <div className="card card--teal">
      <div className="plan-meta">
        <div>
          <span className="field-label" style={{ marginBottom: 4 }}>
            {plan ? `Plan para ${friendlyDate(plan.date)}` : "Plan de mañana"}
          </span>
          <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
            <div className="progress">
              <div className="progress__bar" style={{ width: `${pct}%` }} />
            </div>
            <span className="streak">
              {done}/{total}
            </span>
          </div>
        </div>
        <button className="btn btn--primary" onClick={onGenerate} disabled={generating || loading}>
          {generating ? "Rodando…" : plan ? "Regenerar plan" : "Generar plan de mañana"}
        </button>
      </div>

      {generating && (
        <div className="loader" style={{ padding: "26px 0" }}>
          <span className="reel" />
          <span className="reel reel--inner" />
          <span className="loader__text">
            Cruzando 7 días · Calendar · Notion · OpenRouter
          </span>
        </div>
      )}

      {!generating && loading && (
        <>
          <div className="skeleton" />
          <div className="skeleton" />
          <div className="skeleton" />
        </>
      )}

      {!generating && !loading && !plan && (
        <div className="empty">
          <span className="empty__icon">🎬</span>
          <div className="empty__title">Sin plan todavía</div>
          <p style={{ marginTop: 8 }}>
            Escribe tu cierre de noche y pulsa <b>Generar plan de mañana</b>.
            <br />
            La IA cruzará tus últimos 7 días, Google Calendar y Notion.
          </p>
        </div>
      )}

      {!generating && !loading && plan && (
        <>
          <div className="timeline">
            {plan.blocks.map((b, i) => (
              <div
                key={b.id}
                className={`block block--${b.source}${b.done ? " block--done" : ""}`}
                style={{ animationDelay: `${i * 0.07}s` }}
              >
                <div className="block__time">
                  {editingId === b.id ? (
                    <div style={{ display: "flex", gap: 6 }}>
                      <input
                        className="input input--time"
                        type="time"
                        value={draft.start ?? b.start}
                        onChange={(e) => setDraft({ ...draft, start: e.target.value })}
                      />
                      <input
                        className="input input--time"
                        type="time"
                        value={draft.end ?? b.end}
                        onChange={(e) => setDraft({ ...draft, end: e.target.value })}
                      />
                    </div>
                  ) : (
                    <>
                      {b.start} — {b.end}
                      <small>
                        {b.source === "calendar" ? "evento fijo" : "sugerido por IA"}
                      </small>
                    </>
                  )}
                </div>

                <div>
                  <span className={`badge badge--${b.source}`}>
                    {b.source === "calendar" ? "📌 Calendar" : b.source === "ai" ? "✦ IA" : "✎ manual"}
                  </span>{" "}
                  <span className={`badge badge--${b.priority}`}>{b.priority}</span>
                  {editingId === b.id ? (
                    <input
                      className="input"
                      value={draft.activity ?? b.activity}
                      onChange={(e) => setDraft({ ...draft, activity: e.target.value })}
                      style={{ marginTop: 6 }}
                    />
                  ) : (
                    <div className="block__activity">{b.activity}</div>
                  )}
                  {b.reason && <div className="block__reason">“{b.reason}”</div>}
                </div>

                <div className="block__actions">
                  {editingId === b.id ? (
                    <>
                      <button className="btn btn--small btn--primary" onClick={() => saveEdit(b)}>
                        Guardar
                      </button>
                      <button className="btn btn--small btn--ghost" onClick={() => setEditingId(null)}>
                        Cancelar
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        className="btn btn--small btn--icon"
                        title="Editar bloque"
                        onClick={() => startEdit(b)}
                      >
                        ✎
                      </button>
                      <button
                        className={`check${b.done ? " check--on" : ""}`}
                        title={b.done ? "Marcar pendiente" : "Marcar completado"}
                        onClick={() => onToggleDone(b)}
                      >
                        ✓
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>

          {(ajuste || plan.ajuste_realista) && (
            <div className="adjust">
              <strong>Ajuste realista</strong>
              {ajuste || plan.ajuste_realista}
            </div>
          )}

          {modo === "fallback" && detalle && (
            <div className="adjust" style={{ borderLeftColor: "var(--rose)" }}>
              <strong style={{ color: "var(--rose)" }}>Modo respaldo local</strong>
              {detalle}
            </div>
          )}

          <p className="section-note">
            Los bloques 📌 provienen de Google Calendar y no se mueven; los ✦ los propuso la IA
            dentro de tus huecos libres. Puedes editarlos o marcarlos como completados.
          </p>
        </>
      )}
    </div>
  );
}
