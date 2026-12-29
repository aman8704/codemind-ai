import { useState, type FormEvent } from "react";

import { api, type Repository } from "../api/client";
import { parseRepositoryUrl } from "../api/repositoryUrl";
import { Button, ErrorText, inputClass } from "./ui";

export function AnalyzeForm({ onAdded }: { onAdded: (repository: Repository) => void }) {
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function analyze(event: FormEvent) {
    event.preventDefault();
    if (!parseRepositoryUrl(url)) {
      setError("Enter a URL like https://github.com/owner/repository");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const { repository } = await api.analyze(url.trim());
      setUrl("");
      setBusy(false);
      onAdded(repository);
    } catch (reason) {
      setError((reason as Error).message);
      setBusy(false);
    }
  }

  return (
    <div>
      <form
        onSubmit={analyze}
        noValidate
        className="mx-auto flex max-w-2xl flex-col gap-3 rounded-2xl border border-line bg-surface p-3 shadow-xl shadow-indigo-500/10 sm:flex-row"
      >
        <label htmlFor="repository-url" className="sr-only">
          GitHub repository URL
        </label>
        <input
          id="repository-url"
          type="url"
          value={url}
          onChange={(event) => setUrl(event.target.value)}
          placeholder="https://github.com/owner/repository"
          className={`min-w-0 flex-1 font-mono ${inputClass}`}
        />
        <Button type="submit" disabled={busy}>
          {busy ? "Starting…" : "Analyze Repository"}
        </Button>
      </form>
      <div className="mt-3 text-center">
        <ErrorText message={error} />
      </div>
    </div>
  );
}
