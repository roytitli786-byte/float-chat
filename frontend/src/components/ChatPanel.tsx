import type { FormEvent, KeyboardEvent } from "react";
import type { ApiError } from "../lib/api/errors";
import type { ChatResponse } from "../lib/api/types";
import ApiErrorNotice from "./ApiErrorNotice";

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  result?: ChatResponse;
}

const EXAMPLE_QUESTIONS = [
  "Show floats in the Arabian Sea",
  "Temperature depth profile in the Bay of Bengal",
  "Salinity trend over time in the Arabian Sea",
  "T-S diagram for the Indian Ocean",
];

interface ChatPanelProps {
  messages: ChatMessage[];
  draft: string;
  isSending: boolean;
  error: ApiError | null;
  selectedResultId: number | null;
  onDraftChange: (value: string) => void;
  onSend: (question: string) => void;
  onCancel: () => void;
  onNewChat: () => void;
  onSelectResult: (messageId: number) => void;
  onRetry: () => void;
}

export default function ChatPanel({
  messages,
  draft,
  isSending,
  error,
  selectedResultId,
  onDraftChange,
  onSend,
  onCancel,
  onNewChat,
  onSelectResult,
  onRetry,
}: ChatPanelProps) {
  const hasUserMessage = messages.some((message) => message.role === "user");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSend(draft);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      event.currentTarget.form?.requestSubmit();
    }
  }

  return (
    <section className="chat-column" aria-labelledby="conversation-title">
      <header className="chat-column-header">
        <div>
          <p className="eyebrow">FLOATCHAT</p>
          <h2 id="conversation-title">Ocean research assistant</h2>
        </div>
        <button type="button" className="secondary-button" onClick={onNewChat}>New chat</button>
      </header>

      <div className="chat-messages" aria-live="polite" aria-relevant="additions text">
        {messages.map((message) => (
          <article className={`chat-message chat-message-${message.role}`} key={message.id}>
            <span className={`chat-avatar chat-avatar-${message.role}`} aria-hidden="true">
              {message.role === "assistant" ? "F" : "You"}
            </span>
            <div className="chat-message-content">
              <span className="chat-sender">{message.role === "assistant" ? "FloatChat" : "You"}</span>
              <p>{message.content}</p>
              {message.result && (
                <button
                  type="button"
                  className={selectedResultId === message.id ? "view-result-button view-result-active" : "view-result-button"}
                  onClick={() => onSelectResult(message.id)}
                >
                  {selectedResultId === message.id ? "Showing results" : "View results"}
                  <span aria-hidden="true">→</span>
                </button>
              )}
            </div>
          </article>
        ))}
        {isSending && (
          <div className="chat-loading" role="status">
            <span className="chat-avatar chat-avatar-assistant" aria-hidden="true">F</span>
            <span>Querying ARGO observations…</span>
            <span className="loading-dots" aria-hidden="true"><i /><i /><i /></span>
            <button type="button" className="text-button" onClick={onCancel}>Cancel</button>
          </div>
        )}
      </div>

      {!hasUserMessage && (
        <div className="example-questions">
          <p>START WITH A QUESTION</p>
          {EXAMPLE_QUESTIONS.map((question) => (
            <button type="button" key={question} onClick={() => onSend(question)}>
              {question}<span aria-hidden="true">↗</span>
            </button>
          ))}
        </div>
      )}

      <div className="chat-composer">
        {error && <ApiErrorNotice error={error} onRetry={onRetry} />}
        <form className="composer" onSubmit={handleSubmit}>
          <label className="sr-only" htmlFor="question">Ask about ocean observations</label>
          <textarea
            id="question"
            name="question"
            value={draft}
            onChange={(event) => onDraftChange(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about floats, temperature, salinity, or an ocean region…"
            rows={2}
            maxLength={1000}
            disabled={isSending}
          />
          <div className="composer-footer">
            <span><kbd>Enter</kbd> to send <span className="hint-divider">·</span> <kbd>Shift + Enter</kbd> for a new line</span>
            <button className="primary-button" type="submit" disabled={!draft.trim() || isSending}>
              Explore <span aria-hidden="true">↑</span>
            </button>
          </div>
        </form>
        <p className="question-tips">
          Tip: mention a basin, “float 2902201”, or “unfiltered” to explore all QC flags.
        </p>
      </div>
    </section>
  );
}
