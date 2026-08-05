import type { ParsedTask, Task, TaskDraft } from "./types";

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(`${init?.method ?? "GET"} ${path} failed (${response.status}): ${body}`);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export const api = {
  listTasks: () => request<Task[]>("/api/tasks"),

  createTask: (draft: TaskDraft) =>
    request<Task>("/api/tasks", { method: "POST", body: JSON.stringify(draft) }),

  updateTask: (id: number, patch: Partial<TaskDraft & { done: boolean }>) =>
    request<Task>(`/api/tasks/${id}`, { method: "PATCH", body: JSON.stringify(patch) }),

  deleteTask: (id: number) => request<void>(`/api/tasks/${id}`, { method: "DELETE" }),

  parseTaskText: (text: string) =>
    request<ParsedTask>("/api/assistant/parse", {
      method: "POST",
      body: JSON.stringify({ text }),
    }),
};
