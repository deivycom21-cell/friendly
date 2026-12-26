import { useEffect, useRef, useState } from "react";

interface Props {
  onSave: (text: string, logros: string[], notas: string) => Promise<void>;
  saving: boolean;
  savedAt: string | null;
}

const PLACEHOLDERS = [
  "Hoy logré terminar la propuesta… me distraje con correos por la tarde…",
  "Buen día: cerré dos pendientes. Mañana necesito un bloque largo sin reuniones…",
  "Cansado pero productivo. Quedó pendiente llamar al dentista…",
];

export default function NightEntry({ onSave, saving, savedAt }: Props) {
  const [text, setText] = useState("");
  const [logros, setLogros] = useState("");
  const [notas, setNotas] = useState("");
  const [placeholder] = useState(
    () => PLACEHOLDERS[Math.floor(Math.random() * PLACEHOLDERS.length)]
  );
  const areaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = areaRef.current;
    if (!el) return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        submit();
      }
    };
    el.addEventListener("keydown", onKey as EventListener);
    return () => el.removeEventListener("keydown", onKey as EventListener);
  });

  async function submit() {
    if (!text.trim() || saving) return;
    const lista = logros
      .split("\n")
      .map((s) => s.replace(/^[-•*]\s*/, "").trim())
      .filter(Boolean);
    await onSave(text.trim(), lista, notas.trim());
    setText("");
    setLogros("");
    setNotas("");
  }

  return (
    <div className="card card--gold">
      <label className="field-label" htmlFor="night">
        Cierre de noche · cómo te fue hoy
      </label>
      <textarea
        id="night"
        ref={areaRef}
        className="textarea"
        value={text}
        placeholder={placeholder}
        onChange={(e) => setText(e.target.value)}
        autoFocus
      />
      <div className="char-count">{text.length} caracteres</div>

      <div className="form-grid">
        <div>
          <label className="field-label" htmlFor="logros">Qué logré hoy (uno por línea)</label>
          <textarea
            id="logros"
            className="textarea"
            style={{ minHeight: 92 }}
            value={logros}
            placeholder={"Terminar el informe\nIr al gym\nResponder emails"}
            onChange={(e) => setLogros(e.target.value)}
          />
        </div>
        <div>
          <label className="field-label" htmlFor="notas">Detalle para mañana</label>
          <textarea
            id="notas"
            className="textarea"
            style={{ minHeight: 92 }}
            value={notas}
            placeholder="Mañana tengo libre por la tarde; quiero enfocarme en lo importante…"
            onChange={(e) => setNotas(e.target.value)}
          />
        </div>
      </div>

      <div className="form-footer">
        <span className="kbd-hint">
          atajo: <kbd>Ctrl</kbd> + <kbd>Enter</kbd> para guardar
        </span>
        <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
          {savedAt && (
            <span className="kbd-hint" style={{ color: "var(--teal)" }}>
              ✓ guardado {savedAt}
            </span>
          )}
          <button className="btn btn--primary" onClick={submit} disabled={!text.trim() || saving}>
            {saving ? "Guardando…" : "Guardar cierre"}
          </button>
        </div>
      </div>
    </div>
  );
}
