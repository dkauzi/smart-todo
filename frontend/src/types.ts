export type Priority = "low" | "medium" | "high";

export interface Task {
  id: number;
  title: string;
  done: boolean;
  priority: Priority | null;
  due_date: string | null;
  created_at: string;
  updated_at: string;
}

export interface TaskDraft {
  title: string;
  priority?: Priority | null;
  due_date?: string | null;
}

export interface ParsedTask {
  title: string;
  due_date: string | null;
  priority: Priority | null;
  source: "llm" | "fallback";
  warning: string | null;
}
