import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../api";
import type { ParsedTask } from "../types";
import { SmartAddBar } from "./SmartAddBar";

describe("SmartAddBar", () => {
  it("quick-adds the raw text without calling the assistant", async () => {
    const user = userEvent.setup();
    const onCreate = vi.fn().mockResolvedValue(undefined);
    const parseSpy = vi.spyOn(api, "parseTaskText");

    render(<SmartAddBar onCreate={onCreate} />);
    await user.type(screen.getByPlaceholderText(/remind me to/i), "Buy milk");
    await user.click(screen.getByRole("button", { name: "Add" }));

    expect(onCreate).toHaveBeenCalledWith({ title: "Buy milk" });
    expect(parseSpy).not.toHaveBeenCalled();
  });

  it("shows an editable AI preview and confirms it as a task", async () => {
    const user = userEvent.setup();
    const onCreate = vi.fn().mockResolvedValue(undefined);
    const parsed: ParsedTask = {
      title: "Submit taxes",
      due_date: "2026-08-10T12:00:00",
      priority: null,
      source: "llm",
      warning: null,
    };
    vi.spyOn(api, "parseTaskText").mockResolvedValue(parsed);

    render(<SmartAddBar onCreate={onCreate} />);
    await user.type(
      screen.getByPlaceholderText(/remind me to/i),
      "submit taxes next monday at noon"
    );
    await user.click(screen.getByRole("button", { name: "Add with AI" }));

    await waitFor(() => expect(screen.getByText("AI parsed")).toBeInTheDocument());
    expect(screen.getByDisplayValue("Submit taxes")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Confirm & add" }));

    expect(onCreate).toHaveBeenCalledWith({
      title: "Submit taxes",
      priority: null,
      due_date: "2026-08-10T12:00:00",
    });
  });

  it("labels a degraded response as an offline fallback and surfaces the warning", async () => {
    const user = userEvent.setup();
    const parsed: ParsedTask = {
      title: "Buy milk",
      due_date: null,
      priority: null,
      source: "fallback",
      warning: "AI parsing is not configured (no API key)",
    };
    vi.spyOn(api, "parseTaskText").mockResolvedValue(parsed);

    render(<SmartAddBar onCreate={vi.fn()} />);
    await user.type(screen.getByPlaceholderText(/remind me to/i), "Buy milk");
    await user.click(screen.getByRole("button", { name: "Add with AI" }));

    await waitFor(() => expect(screen.getByText("Offline fallback")).toBeInTheDocument());
    expect(screen.getByText("AI parsing is not configured (no API key)")).toBeInTheDocument();
  });
});
