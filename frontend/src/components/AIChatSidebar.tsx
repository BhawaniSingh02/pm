"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import type { AIChatMessage } from "@/lib/api";

type AIChatSidebarProps = {
  messages: AIChatMessage[];
  onSend: (message: string) => Promise<void> | void;
  isThinking: boolean;
  error: string | null;
};

export const AIChatSidebar = ({
  messages,
  onSend,
  isThinking,
  error,
}: AIChatSidebarProps) => {
  const [draft, setDraft] = useState("");
  const messageListRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const node = messageListRef.current;
    if (!node) {
      return;
    }
    node.scrollTop = node.scrollHeight;
  }, [messages, isThinking]);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const nextMessage = draft.trim();
    if (!nextMessage || isThinking) {
      return;
    }
    setDraft("");
    await onSend(nextMessage);
  };

  return (
    <aside className="flex h-[calc(100vh-100px)] max-h-[800px] min-h-[500px] flex-col rounded-2xl border border-[var(--stroke)] bg-white p-4 shadow-[0_4px_16px_rgba(3,33,71,0.07)]">
      <div className="border-b border-[var(--stroke)] pb-4">
        <p className="text-xs font-semibold uppercase tracking-[0.25em] text-[var(--gray-text)]">
          AI Assistant
        </p>
        <h2 className="mt-2 font-display text-xl font-semibold text-[var(--navy-dark)]">
          Board Chat
        </h2>
        <p className="mt-2 text-sm text-[var(--gray-text)]">
          Ask for edits or card moves. The AI can update the board automatically.
        </p>
      </div>

      <div ref={messageListRef} className="mt-4 flex-1 space-y-3 overflow-y-auto pr-1">
        {messages.length === 0 ? (
          <p className="rounded-2xl border border-dashed border-[var(--stroke)] px-4 py-3 text-sm text-[var(--gray-text)]">
            Try: move one backlog item to review.
          </p>
        ) : null}
        {messages.map((message) => (
          <div
            key={message.clientId}
            className={
              message.role === "user"
                ? "ml-auto max-h-40 max-w-[90%] overflow-y-auto rounded-2xl bg-[var(--primary-blue)] px-4 py-3 text-sm text-white"
                : "mr-auto max-h-48 max-w-[90%] overflow-y-auto rounded-2xl border border-[var(--stroke)] bg-[var(--surface)] px-4 py-3 text-sm text-[var(--navy-dark)]"
            }
          >
            {message.content}
          </div>
        ))}
        {isThinking ? (
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[var(--primary-blue)]">
            Thinking...
          </p>
        ) : null}
      </div>

      {error ? (
        <p role="alert" className="mt-3 text-sm font-medium text-[var(--secondary-purple)]">
          {error}
        </p>
      ) : null}

      <form onSubmit={handleSubmit} className="mt-4 flex gap-2">
        <input
          aria-label="AI message"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder="Ask AI to update the board..."
          className="flex-1 rounded-xl border border-[var(--stroke)] px-3 py-2 text-sm outline-none focus:border-[var(--primary-blue)]"
        />
        <button
          type="submit"
          disabled={isThinking}
          className="rounded-xl bg-[var(--secondary-purple)] px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-white disabled:opacity-60"
        >
          Send
        </button>
      </form>
    </aside>
  );
};
