import type { HabitsOut } from "../types";

interface Props {
  habits: HabitsOut | null;
  loading: boolean;
}

export default function HabitsPanel({ habits, loading }: Props) {
  if (loading) {
    return (
      <>
        <div className="skeleton" />
        <div className="skeleton" />
      </>
    );
  }

  if (!habits || habits.habits.length === 0) {
    return (
      <div className="empty">
        <span className="empty__icon">🔥</span>
        <div className="empty__title">Sin hábitos</div>
        <p style={{ marginTop: 8 }}>
          Conecta Notion y comparte tu base de hábitos con la integración interna.
        </p>
      </div>
    );
  }

  const cumplidos = habits.habits.filter((h) => h.cumplido).length;

  return (
    <div className="card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <span className="field-label">Notion · hábitos activos</span>
        <span className="streak">
          {cumplidos}/{habits.habits.length} hoy
        </span>
      </div>

      {habits.cached && (
        <div className="adjust" style={{ marginTop: 10, borderLeftColor: "var(--rose)" }}>
          <strong style={{ color: "var(--rose)" }}>Respaldo local</strong>
          {habits.detail}
        </div>
      )}

      <div style={{ marginTop: 6 }}>
        {habits.habits.map((h) => (
          <div className="habit" key={h.nombre}>
            <div className={`habit__flame${h.racha >= 3 ? " habit__flame--hot" : ""}`}>
              {h.cumplido ? "✅" : "🔥"}
            </div>
            <div>
              <div className="habit__name">{h.nombre}</div>
              <div className="habit__meta">
                <span className="streak">{h.racha} días de racha</span> · {h.estado}
              </div>
            </div>
            <span className={`habit__state habit__state--${h.cumplido ? "done" : "pending"}`}>
              {h.cumplido ? "cumplido" : "pendiente"}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
