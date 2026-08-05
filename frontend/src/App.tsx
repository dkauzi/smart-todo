import { useEffect, useState } from "react";
import "./App.css";
import { api } from "./api";
import { AddTaskForm } from "./components/AddTaskForm";
import { TaskList } from "./components/TaskList";
import type { Task, TaskDraft } from "./types";

export default function App() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listTasks()
      .then(setTasks)
      .catch(() => setLoadError("Couldn't reach the API. Is the backend running?"))
      .finally(() => setLoading(false));
  }, []);

  const handleCreate = async (draft: TaskDraft) => {
    const task = await api.createTask(draft);
    setTasks((prev) => [task, ...prev]);
  };

  const handleToggle = async (task: Task) => {
    const updated = await api.updateTask(task.id, { done: !task.done });
    setTasks((prev) => prev.map((t) => (t.id === task.id ? updated : t)));
  };

  const handleRename = async (task: Task, title: string) => {
    const updated = await api.updateTask(task.id, { title });
    setTasks((prev) => prev.map((t) => (t.id === task.id ? updated : t)));
  };

  const handleDelete = async (task: Task) => {
    await api.deleteTask(task.id);
    setTasks((prev) => prev.filter((t) => t.id !== task.id));
  };

  return (
    <main className="app">
      <h1>Smart Todo</h1>

      <AddTaskForm onCreate={handleCreate} />

      {loading && <p className="empty-state">Loading tasks…</p>}
      {loadError && <p className="smart-add__error">{loadError}</p>}
      {!loading && !loadError && (
        <TaskList
          tasks={tasks}
          onToggle={handleToggle}
          onRename={handleRename}
          onDelete={handleDelete}
        />
      )}
    </main>
  );
}
