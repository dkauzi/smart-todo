import { useState } from "react";
import type { TaskDraft } from "../types";

interface Props {
  onCreate: (draft: TaskDraft) => Promise<void>;
}

export function AddTaskForm({ onCreate }: Props) {
  const [text, setText] = useState("");

  const handleAdd = async () => {
    const title = text.trim();
    if (!title) return;
    await onCreate({ title });
    setText("");
  };

  return (
    <div className="smart-add__row">
      <input
        className="smart-add__input"
        placeholder="What needs doing?"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") handleAdd();
        }}
      />
      <button onClick={handleAdd} disabled={!text.trim()}>
        Add
      </button>
    </div>
  );
}
