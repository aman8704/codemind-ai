import { useState } from "react";
import { useParams } from "react-router";

import { api, type Finding, type Review as Report } from "../api/client";
import { useAsync } from "../api/useAsync";
import { FileViewer, type FileRef } from "../components/FileViewer";
import { Markdown } from "../components/Markdown";
import { Button, Card, ErrorText, inputClass, Page } from "../components/ui";

const CATEGORIES = [
  ["bug", "Bugs"],
  ["security", "Security"],
  ["performance", "Performance"],
  ["quality", "Code quality"],
];
const SEVERITY: Record<string, string> = {
  high: "text-danger",
  medium: "text-warn",
  low: "text-muted",
};

export function Review() {
  const { repositoryId = "" } = useParams();
  return <ReviewPage key={repositoryId} repositoryId={repositoryId} />;
}

function ReviewPage({ repositoryId }: { repositoryId: string }) {
  const files = useAsync(() => api.files(repositoryId), [repositoryId]);
  const past = useAsync(() => api.reviews(repositoryId), [repositoryId]);
  const [filter, setFilter] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [includeAi, setIncludeAi] = useState(true);
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<FileRef | null>(null);

  const visible = files.data?.filter((f) => f.path.toLowerCase().includes(filter.toLowerCase()));

  function toggle(path: string) {
    setSelected((all) => (all.includes(path) ? all.filter((p) => p !== path) : [...all, path]));
  }

  async function run() {
    setBusy(true);
    setError(null);
    try {
      setReport(await api.review(repositoryId, selected, includeAi));
      past.reload();
    } catch (reason) {
      setError((reason as Error).message);
    }
    setBusy(false);
  }

  const finding = (item: Finding, index: number) => (
    <li key={index} className="border-t border-line pt-3">
      <p className="text-sm">
        <span className={`mr-2 font-semibold uppercase ${SEVERITY[item.severity]}`}>
          {item.severity}
        </span>
        {item.title}
      </p>
      <button
        type="button"
        onClick={() => setOpen({ path: item.path, start: item.line })}
        className="font-mono text-xs break-all text-accent hover:underline"
      >
        {item.path}:{item.line}
      </button>
      <span className="ml-2 text-xs text-muted">
        {item.tool} {item.rule}
      </span>
      {item.explanation !== item.title && (
        <p className="mt-1 text-sm text-muted">{item.explanation}</p>
      )}
      {item.suggestion && <Markdown>{item.suggestion}</Markdown>}
    </li>
  );

  return (
    <Page title="Code Review">
      <Card title={`Select up to 10 files (${selected.length} selected)`}>
        <input
          aria-label="Filter files"
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
          placeholder="Filter files"
          className={`w-full ${inputClass}`}
        />
        <div className="mt-2 max-h-56 overflow-auto">
          {visible?.map((file) => (
            <label key={file.path} className="flex gap-2 py-1 font-mono text-xs break-all">
              <input
                type="checkbox"
                checked={selected.includes(file.path)}
                disabled={selected.length >= 10 && !selected.includes(file.path)}
                onChange={() => toggle(file.path)}
              />
              {file.path}
            </label>
          ))}
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-4">
          <Button onClick={run} disabled={busy || selected.length === 0}>
            {busy ? "Reviewing…" : "Run review"}
          </Button>
          <label className="flex gap-2 text-sm">
            <input type="checkbox" checked={includeAi} onChange={() => setIncludeAi(!includeAi)} />
            Include AI suggestions
          </label>
        </div>
      </Card>
      <ErrorText message={error ?? files.error} />
      {past.data && past.data.length > 0 && (
        <select
          aria-label="Past reviews"
          value={report?.id ?? ""}
          onChange={(e) => setReport(past.data?.find((r) => r.id === e.target.value) ?? null)}
          className={`max-w-full ${inputClass}`}
        >
          <option value="">Past reviews</option>
          {past.data.map((r) => (
            <option key={r.id} value={r.id}>
              {new Date(r.created_at).toLocaleString()} · {r.file_paths.join(", ").slice(0, 60)}
            </option>
          ))}
        </select>
      )}
      {report && (
        <>
          {Object.keys(report.tools).length > 0 && (
            <p className="text-xs text-muted">
              {Object.entries(report.tools)
                .map(([name, state]) => `${name}: ${state}`)
                .join(" · ")}
            </p>
          )}
          {(["static", "ai"] as const).map((origin) => {
            const items = report.findings.filter((f) => f.origin === origin);
            return (
              <Card
                key={origin}
                title={
                  origin === "static"
                    ? `Static analysis findings (${items.length}): reported by tools`
                    : `AI suggestions (${items.length}): unverified, check before acting`
                }
              >
                {items.length === 0 && <p className="text-sm text-muted">Nothing reported.</p>}
                {CATEGORIES.map(([key, label]) => {
                  const group = items.filter((f) => f.category === key);
                  return (
                    group.length > 0 && (
                      <div key={key} className="mb-4">
                        <h3 className="mb-2 text-sm font-semibold text-ink">{label}</h3>
                        <ul className="space-y-3">{group.map(finding)}</ul>
                      </div>
                    )
                  );
                })}
              </Card>
            );
          })}
        </>
      )}
      {open && (
        <FileViewer repositoryId={repositoryId} file={open} onClose={() => setOpen(null)} />
      )}
    </Page>
  );
}
