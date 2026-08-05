import { useState } from "react";
import type { Task } from "../types";

interface Props {
  task: Task;
  onToggle: (task: Task) => void;
  onRename: (task: Task, title: string) => void;
  onDelete: (task: Task) => void;
}

function formatDueDate(iso: string | null): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  const sameYear = date.getFullYear() === new Date().getFullYear();
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: sameYear ? undefined : "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function TaskItem({ task, onToggle, onRename, onDelete }: Props) {
  const [editing, setEditing] = useState(false);
  const [draftTitle, setDraftTitle] = useState(task.title);

  const commitRename = () => {
    setEditing(false);
    const trimmed = draftTitle.trim();
    if (trimmed && trimmed !== task.title) {
      onRename(task, trimmed);
    } else {
      setDraftTitle(task.title);
    }
  };

  const dueLabel = formatDueDate(task.due_date);

  return (
    <li className={`task-item${task.done ? " task-item--done" : ""}`}>
      <input
        type="checkbox"
        checked={task.done}
        onChange={() => onToggle(task)}
        aria-label={`Mark "${task.title}" as ${task.done ? "not done" : "done"}`}
      />

      {editing ? (
        <input
          className="task-item__title-input"
          autoFocus
          value={draftTitle}
          onChange={(e) => setDraftTitle(e.target.value)}
          onBlur={commitRename}
          onKeyDown={(e) => {
            if (e.key === "Enter") commitRename();
            if (e.key === "Escape") {
              setDraftTitle(task.title);
              setEditing(false);
            }
          }}
        />
      ) : (
        <span className="task-item__title" onClick={() => setEditing(true)}>
          {task.title}
        </span>
      )}

      <div className="task-item__meta">
        {task.priority && (
          <span className={`badge badge--${task.priority}`}>{task.priority}</span>
        )}
        {dueLabel && <span className="badge badge--date">{dueLabel}</span>}
      </div>

      <button
        className="task-item__delete"
        onClick={() => onDelete(task)}
        aria-label={`Delete "${task.title}"`}
      >
        ×
      </button>
    </li>
  );
}
