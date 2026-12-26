export interface ToastMsg {
  id: number;
  title: string;
  message: string;
  kind: "ok" | "error" | "info";
}

interface Props {
  toasts: ToastMsg[];
}

export default function ToastStack({ toasts }: Props) {
  return (
    <div className="toasts" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className={`toast toast--${t.kind === "ok" ? "success" : t.kind}`}>
          <div className="toast__title">{t.title}</div>
          {t.message}
        </div>
      ))}
    </div>
  );
}
