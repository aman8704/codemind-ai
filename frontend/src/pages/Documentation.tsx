import { useState } from "react";
import { useParams } from "react-router";

import { api } from "../api/client";
import { useAsync } from "../api/useAsync";
import { Markdown } from "../components/Markdown";
import { Button, Card, ErrorText, inputClass, Page } from "../components/ui";

const KINDS = [
  ["readme", "README"],
  ["api", "API documentation"],
  ["architecture", "Architecture"],
  ["onboarding", "Onboarding guide"],
  ["code", "Function and class docs"],
];

export function Documentation() {
  const { repositoryId = "" } = useParams();
  return <DocumentationPage key={repositoryId} repositoryId={repositoryId} />;
}

function DocumentationPage({ repositoryId }: { repositoryId: string }) {
  const documents = useAsync(() => api.documents(repositoryId), [repositoryId]);
  const files = useAsync(() => api.files(repositoryId), [repositoryId]);
  const [kind, setKind] = useState("readme");
  const [path, setPath] = useState("");
  const [shown, setShown] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const current = documents.data?.find((d) => d.id === shown) ?? documents.data?.[0];

  async function generate() {
    setBusy(true);
    setError(null);
    try {
      const created = await api.document(repositoryId, kind, kind === "code" ? path : null);
      setShown(created.id);
      documents.reload();
    } catch (reason) {
      setError((reason as Error).message);
    }
    setBusy(false);
  }

  function download() {
    if (!current) return;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([current.content], { type: "text/markdown" }));
    link.download = current.kind === "readme" ? "README.md" : `${current.kind}.md`;
    link.click();
    URL.revokeObjectURL(link.href);
  }

  return (
    <Page title="Documentation">
      <div className="flex flex-wrap gap-2">
        <select
          aria-label="Document type"
          value={kind}
          onChange={(e) => setKind(e.target.value)}
          className={inputClass}
        >
          {KINDS.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        {kind === "code" && (
          <select
            aria-label="File"
            value={path}
            onChange={(e) => setPath(e.target.value)}
            className={`max-w-full ${inputClass}`}
          >
            <option value="">Choose a file</option>
            {files.data?.map((f) => <option key={f.path}>{f.path}</option>)}
          </select>
        )}
        <Button onClick={generate} disabled={busy || (kind === "code" && !path)}>
          {busy ? "Generating…" : "Generate"}
        </Button>
      </div>
      <ErrorText message={error ?? documents.error} />
      {current && (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <select
              aria-label="Generated documents"
              value={current.id}
              onChange={(e) => setShown(e.target.value)}
              className={`max-w-full ${inputClass}`}
            >
              {documents.data?.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title} · {new Date(d.created_at).toLocaleString()}
                </option>
              ))}
            </select>
            <Button onClick={download}>Download .md</Button>
            <span className="text-xs text-muted">
              {current.ai_generated ? "Includes AI-written text" : "Static analysis only"}
            </span>
          </div>
          <Card>
            <Markdown>{current.content}</Markdown>
          </Card>
        </>
      )}
    </Page>
  );
}
