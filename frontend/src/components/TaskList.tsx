import type { Task } from "../types";
import { TaskItem } from "./TaskItem";

interface Props {
  tasks: Task[];
  onToggle: (task: Task) => void;
  onRename: (task: Task, title: string) => void;
  onDelete: (task: Task) => void;
}

export function TaskList({ tasks, onToggle, onRename, onDelete }: Props) {
  if (tasks.length === 0) {
    return <p className="empty-state">No tasks yet — add one above.</p>;
  }

  const pending = tasks.filter((t) => !t.done);
  const done = tasks.filter((t) => t.done);

  return (
    <>
      <ul className="task-list">
        {pending.map((task) => (
          <TaskItem
            key={task.id}
            task={task}
            onToggle={onToggle}
            onRename={onRename}
            onDelete={onDelete}
          />
        ))}
      </ul>

      {done.length > 0 && (
        <details className="done-section" open>
          <summary>Done ({done.length})</summary>
          <ul className="task-list">
            {done.map((task) => (
              <TaskItem
                key={task.id}
                task={task}
                onToggle={onToggle}
                onRename={onRename}
                onDelete={onDelete}
              />
            ))}
          </ul>
        </details>
      )}
    </>
  );
}
