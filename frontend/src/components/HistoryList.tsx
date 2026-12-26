import { useState } from "react";
import type { DaySummary } from "../types";
import { friendlyDate } from "../api/client";

interface Props {
  days: DaySummary[];
  loading: boolean;
}

export default function HistoryList({ days, loading }: Props) {
  const [open, setOpen] = useState<string | null>(null);

  if (loading) {
    return (
      <>
        <div className="skeleton" />
        <div className="skeleton" />
      </>
    );
  }

  if (days.length === 0) {
    return (
      <div className="empty">
        <span className="empty__icon">🎞️</span>
        <div className="empty__title">Película sin rodar</div>
        <p style={{ marginTop: 8 }}>Tu primer cierre de noche aparecerá aquí.</p>
      </div>
    );
  }

  return (
    <div className="history">
      {days.map((d) => {
        const isOpen = open === d.date;
        return (
          <div className="day" key={d.date}>
            <div className="day__top" onClick={() => setOpen(isOpen ? null : d.date)}>
              <span className={`day__chevron${isOpen ? " day__chevron--open" : ""}`}>▶</span>
              <span className="day__date">{friendlyDate(d.date)}</span>
              <span className="day__stats">
                {d.has_plan ? `🗓 ${d.blocks_count} bloques` : "sin plan"}
                {d.tasks_pending > 0 ? ` · ${d.tasks_pending} pendientes` : ""}
              </span>
            </div>
            <div className={`day__body${isOpen ? " day__body--open" : ""}`}>
              {d.reflection_text && <p className="day__text">{d.reflection_text}</p>}
              {d.logros.length > 0 && (
                <div className="chips">
                  {d.logros.map((l) => (
                    <span className="chip" key={l}>
                      ✓ {l}
                    </span>
                  ))}
                </div>
              )}
              {d.notas_manana && (
                <div className="chips">
                  <span className="chip chip--note">➜ {d.notas_manana}</span>
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
