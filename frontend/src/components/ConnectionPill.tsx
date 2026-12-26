import type { IntegrationStatus } from "../types";

interface Props {
  label: string;
  status?: IntegrationStatus;
  /** estado "desconocido" mientras carga */
  loading?: boolean;
}

export default function ConnectionPill({ label, status, loading }: Props) {
  const cls = loading ? "pill--warn" : status?.connected ? "pill--on" : "pill--off";
  const detail = loading
    ? "Comprobando conexión…"
    : status?.detail || (status?.connected ? "Conectado" : "Sin conexión");

  return (
    <span className={`pill ${cls}`} title={detail}>
      <span className="pill__dot" />
      {label}
    </span>
  );
}
