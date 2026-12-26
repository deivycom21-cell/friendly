export type Prioridad = "alta" | "media" | "baja";
export type BlockSource = "calendar" | "ai" | "manual";

export interface IntegrationStatus {
  connected: boolean;
  detail: string;
}

export interface AppStatus {
  openrouter: IntegrationStatus;
  google_calendar: IntegrationStatus;
  notion: IntegrationStatus;
  model: string;
  today: string;
  tomorrow: string;
}

export interface JournalIn {
  date?: string | null;
  reflection_text: string;
  logros?: string[];
  notas_manana?: string;
}

export interface JournalOut {
  date: string;
  reflection_text: string;
  logros: string[];
  notas_manana: string;
  created_at?: string | null;
}

export interface Block {
  id: number;
  start: string;
  end: string;
  activity: string;
  priority: Prioridad;
  source: BlockSource;
  reason: string;
  done: boolean;
  position: number;
}

export interface Plan {
  date: string;
  generated_at?: string | null;
  ajuste_realista: string;
  blocks: Block[];
}

export interface SugerenciaHabito {
  nombre: string;
  hueco_sugerido: string;
  motivo: string;
}

export interface HabitDetectados {
  cumplidos_hoy: string[];
  pendientes_hoy: string[];
  sugeridos_manana: SugerenciaHabito[];
}

export interface TareasActualizadas {
  nuevas: { titulo: string; prioridad: Prioridad }[];
  completadas: string[];
  reprogramadas: { titulo: string; motivo: string }[];
}

export interface GenerateResult {
  plan: Plan;
  modo: "modelo" | "fallback";
  detalle: string;
  ajuste_realista: string;
  habit_detectados: HabitDetectados;
  tareas_actualizadas: TareasActualizadas;
}

export interface Habit {
  nombre: string;
  estado: string;
  racha: number;
  activo: boolean;
  cumplido: boolean;
}

export interface HabitsOut {
  habits: Habit[];
  cached: boolean;
  detail: string;
}

export interface DaySummary {
  date: string;
  reflection_text: string;
  logros: string[];
  notas_manana: string;
  tasks_pending: number;
  blocks_count: number;
  has_plan: boolean;
}

export interface Task {
  id: number;
  title: string;
  status: string;
  origin: string;
  priority: Prioridad;
  carried_from_date: string | null;
  planned_date: string | null;
}
