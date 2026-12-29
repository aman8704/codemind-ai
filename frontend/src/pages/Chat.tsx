import { useState, type FormEvent } from "react";
import { useParams } from "react-router";

import { api, type Message, type Source } from "../api/client";
import { useAsync } from "../api/useAsync";
import { FileViewer, type FileRef } from "../components/FileViewer";
import { Markdown } from "../components/Markdown";
import { Button, ErrorText, inputClass, Page } from "../components/ui";

const EXAMPLES = ["Explain the overall project architecture.", "Where is authentication implemented?"];

export function Chat() {
  const { repositoryId = "" } = useParams();
  return <Conversation key={repositoryId} repositoryId={repositoryId} />;
}

function Conversation({ repositoryId }: { repositoryId: string }) {
  const sessions = useAsync(() => api.sessions(repositoryId), [repositoryId]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<FileRef | null>(null);

  async function load(id: string | null) {
    setError(null);
    setSessionId(id);
    try {
      setMessages(id ? await api.messages(repositoryId, id) : []);
    } catch (reason) {
      setError((reason as Error).message);
    }
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (text.length < 2 || busy) return;
    setBusy(true);
    setError(null);
    try {
      const reply = await api.chat(repositoryId, text, sessionId);
      setMessages((all) => [
        ...all,
        { role: "user", content: text, sources: [] },
        { role: "assistant", content: reply.answer, sources: reply.sources, warnings: reply.warnings },
      ]);
      setSessionId(reply.session_id);
      setQuestion("");
      sessions.reload();
    } catch (reason) {
      setError((reason as Error).message);
    }
    setBusy(false);
  }

  const chip = (source: Source) => (
    <button
      key={source.number}
      type="button"
      onClick={() => setOpen({ path: source.path, start: source.start_line, end: source.end_line })}
      className={`rounded border px-2 py-1 text-left font-mono text-xs break-all ${
        source.cited ? "border-accent text-accent" : "border-line text-muted"
      }`}
    >
      [{source.number}] {source.path}:{source.start_line}-{source.end_line}
    </button>
  );

  return (
    <Page title="AI Chat">
      <div className="flex flex-wrap items-center gap-2">
        <label htmlFor="history" className="text-sm text-muted">
          History
        </label>
        <select
          id="history"
          value={sessionId ?? ""}
          onChange={(event) => load(event.target.value || null)}
          className={`max-w-full ${inputClass}`}
        >
          <option value="">New conversation</option>
          {sessions.data?.map((s) => (
            <option key={s.id} value={s.id}>
              {s.title}
            </option>
          ))}
        </select>
      </div>
      {messages.length === 0 && (
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((example) => (
            <button
              key={example}
              type="button"
              onClick={() => setQuestion(example)}
              className="rounded-full border border-line px-3 py-1 text-sm text-muted"
            >
              {example}
            </button>
          ))}
        </div>
      )}
      <ol className="max-w-3xl space-y-4" aria-live="polite">
        {messages.map((message, index) => (
          <li
            key={index}
            className={`rounded-lg p-4 ${message.role === "user" ? "bg-raised" : "border border-line"}`}
          >
            <Markdown>{message.content}</Markdown>
            {message.warnings?.map((warning) => (
              <p key={warning} className="mt-2 text-xs text-warn">
                {warning}
              </p>
            ))}
            {message.sources.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">{message.sources.map(chip)}</div>
            )}
          </li>
        ))}
      </ol>
      <ErrorText message={error ?? sessions.error} />
      <form onSubmit={send} className="flex max-w-3xl gap-2">
        <label htmlFor="question" className="sr-only">
          Question
        </label>
        <input
          id="question"
          value={question}
          maxLength={2000}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Ask about this codebase"
          className={`min-w-0 flex-1 ${inputClass}`}
        />
        <Button type="submit" disabled={busy}>
          {busy ? "Thinking…" : "Send"}
        </Button>
      </form>
      {open && (
        <FileViewer repositoryId={repositoryId} file={open} onClose={() => setOpen(null)} />
      )}
    </Page>
  );
}
