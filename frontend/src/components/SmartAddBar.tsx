import { useState } from "react";
import { api } from "../api";
import type { ParsedTask, Priority, TaskDraft } from "../types";

interface Props {
  onCreate: (draft: TaskDraft) => Promise<void>;
}

function toDatetimeLocal(iso: string | null): string {
  if (!iso) return "";
  // <input type="datetime-local"> wants "YYYY-MM-DDTHH:mm", no seconds/offset.
  return iso.slice(0, 16);
}

const PRIORITIES: Priority[] = ["low", "medium", "high"];

export function SmartAddBar({ onCreate }: Props) {
  const [text, setText] = useState("");
  const [parsing, setParsing] = useState(false);
  const [preview, setPreview] = useState<ParsedTask | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reset = () => {
    setText("");
    setPreview(null);
    setError(null);
  };

  const handleQuickAdd = async () => {
    const title = text.trim();
    if (!title) return;
    await onCreate({ title });
    reset();
  };

  const handleParse = async () => {
    const trimmed = text.trim();
    if (!trimmed) return;
    setParsing(true);
    setError(null);
    try {
      const parsed = await api.parseTaskText(trimmed);
      setPreview(parsed);
    } catch {
      setError("Couldn't reach the assistant. You can still add the task as plain text.");
    } finally {
      setParsing(false);
    }
  };

  const handleConfirm = async () => {
    if (!preview) return;
    await onCreate({
      title: preview.title,
      priority: preview.priority,
      due_date: preview.due_date,
    });
    reset();
  };

  return (
    <div className="smart-add">
      <div className="smart-add__row">
        <input
          className="smart-add__input"
          placeholder='Try: "remind me to submit taxes next Monday at noon"'
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !preview) handleParse();
          }}
        />
        <button onClick={handleQuickAdd} disabled={!text.trim()}>
          Add
        </button>
        <button
          className="smart-add__ai-button"
          onClick={handleParse}
          disabled={!text.trim() || parsing}
        >
          {parsing ? "Thinking…" : "Add with AI"}
        </button>
      </div>

      {error && <p className="smart-add__error">{error}</p>}

      {preview && (
        <div className="smart-add__preview">
          <div className="smart-add__preview-header">
            <span className={`badge badge--source-${preview.source}`}>
              {preview.source === "llm" ? "AI parsed" : "Offline fallback"}
            </span>
            {preview.warning && <span className="smart-add__warning">{preview.warning}</span>}
          </div>

          <label>
            Title
            <input
              value={preview.title}
              onChange={(e) => setPreview({ ...preview, title: e.target.value })}
            />
          </label>

          <div className="smart-add__preview-fields">
            <label>
              Due
              <input
                type="datetime-local"
                value={toDatetimeLocal(preview.due_date)}
                onChange={(e) =>
                  setPreview({ ...preview, due_date: e.target.value || null })
                }
              />
            </label>

            <label>
              Priority
              <select
                value={preview.priority ?? ""}
                onChange={(e) =>
                  setPreview({
                    ...preview,
                    priority: (e.target.value || null) as Priority | null,
                  })
                }
              >
                <option value="">None</option>
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="smart-add__preview-actions">
            <button onClick={handleConfirm}>Confirm & add</button>
            <button className="secondary" onClick={reset}>
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
