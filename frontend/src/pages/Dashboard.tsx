import { useEffect, useState } from "react";
import { useParams } from "react-router";

import { api, type Repository } from "../api/client";
import { buildTree } from "../api/tree";
import { useAsync } from "../api/useAsync";
import { FileTree } from "../components/FileTree";
import { FileViewer, type FileRef } from "../components/FileViewer";
import { Mermaid } from "../components/Mermaid";
import { Button, Card, ErrorText, Page } from "../components/ui";

const DONE = ["ready", "failed"];

export function Dashboard() {
  const { repositoryId = "" } = useParams();
  return <RepositoryPage key={repositoryId} repositoryId={repositoryId} />;
}

function RepositoryPage({ repositoryId }: { repositoryId: string }) {
  const repository = useAsync(() => api.repository(repositoryId), [repositoryId]);
  const status = useAsync(() => api.status(repositoryId), [repositoryId]);
  const current = status.data?.status;
  const [actionError, setActionError] = useState<string | null>(null);

  // Poll while indexing, then refresh the repository details once.
  useEffect(() => {
    if (!current) return;
    if (DONE.includes(current)) {
      repository.reload();
      return;
    }
    const timer = setTimeout(status.reload, 1500);
    return () => clearTimeout(timer);
  }, [status.data]);

  const repo = repository.data;
  if (!repo) return <ErrorText message={repository.error} />;
  const job = status.data?.job;

  async function reanalyze(url: string) {
    setActionError(null);
    try {
      await api.analyze(url);
      status.reload();
    } catch (reason) {
      setActionError((reason as Error).message);
    }
  }

  return (
    <Page title={`${repo.owner}/${repo.name}`}>
      <p className="text-muted">{repo.description ?? "No description."}</p>
      <ErrorText message={actionError ?? status.error ?? status.data?.error_message ?? null} />
      {current && !DONE.includes(current) && (
        <Card title={`Status: ${current}`}>
          <progress
            className="w-full accent-emerald-500"
            max={job?.total_files || 1}
            value={job?.total_files ? job.processed_files : undefined}
          />
          <p className="mt-1 text-xs text-muted">
            {job?.total_files
              ? `${job.processed_files} of ${job.total_files} files`
              : "Fetching from GitHub…"}
          </p>
        </Card>
      )}
      {current && DONE.includes(current) && (
        <Button onClick={() => reanalyze(repo.url)}>Re-analyze latest commit</Button>
      )}
      {job && job.errors.length > 0 && (
        <Card title="Indexing errors">
          <ul className="text-xs text-danger">
            {job.errors.map((item, index) => (
              <li key={index}>
                {item.path} {item.error}
              </li>
            ))}
          </ul>
        </Card>
      )}
      {current === "ready" && <Overview repository={repo} />}
    </Page>
  );
}

function Overview({ repository }: { repository: Repository }) {
  const { id, commit_sha } = repository;
  const files = useAsync(() => api.files(id), [id, commit_sha]);
  const architecture = useAsync(() => api.architecture(id), [id, commit_sha]);
  const [open, setOpen] = useState<FileRef | null>(null);
  const bytes = Object.values(repository.languages).reduce((a, b) => a + b, 0);
  const skipped = Object.entries(repository.skipped);
  const facts = architecture.data;
  const link = (path: string, line?: number) => (
    <button
      type="button"
      onClick={() => setOpen({ path, start: line })}
      className="text-left font-mono text-xs break-all text-accent hover:underline"
    >
      {path}
      {line ? `:${line}` : ""}
    </button>
  );

  return (
    <>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Repository">
          <p className="text-sm">{repository.file_count} files indexed</p>
          <p className="text-sm text-muted">
            {repository.default_branch} @ {commit_sha?.slice(0, 7)}
          </p>
          {skipped.length > 0 && (
            <p className="mt-2 text-xs text-muted">
              Skipped: {skipped.map(([k, v]) => `${v} ${k.replaceAll("_", " ")}`).join(", ")}
            </p>
          )}
        </Card>
        <Card title="Languages">
          {Object.entries(repository.languages).map(([name, size]) => (
            <p key={name} className="flex justify-between text-sm">
              <span>{name}</span>
              <span className="text-muted">{((size / bytes) * 100).toFixed(1)}%</span>
            </p>
          ))}
        </Card>
        <Card title="Entry points">
          {facts?.entry_points.length === 0 && (
            <p className="text-sm text-muted">None detected</p>
          )}
          {facts?.entry_points.map((path) => <div key={path}>{link(path)}</div>)}
        </Card>
      </div>
      <div className="grid gap-4 lg:grid-cols-[18rem_1fr]">
        <Card title="Files">
          <div className="max-h-[36rem] overflow-auto">
            <FileTree
              nodes={buildTree(files.data?.map((f) => f.path) ?? [])}
              onOpen={(path) => setOpen({ path })}
            />
          </div>
          <ErrorText message={files.error} />
        </Card>
        <div className="min-w-0 space-y-4">
          <Card title="Module dependencies">
            <ErrorText message={architecture.error} />
            {facts && <Mermaid chart={facts.diagram} />}
          </Card>
          {facts && (
            <Card title={`Important files (${facts.symbol_count} classes and functions found)`}>
              {facts.important_files.map((file) => (
                <p key={file.path} className="flex justify-between gap-3">
                  {link(file.path)}
                  <span className="text-xs whitespace-nowrap text-muted">{file.imported_by} importers</span>
                </p>
              ))}
            </Card>
          )}
          {facts && facts.endpoints.length > 0 && (
            <Card title="API endpoints">
              {facts.endpoints.map((e, i) => (
                <p key={i} className="text-sm">
                  <span className="font-mono">
                    {e.method} {e.route}
                  </span>{" "}
                  {link(e.path, e.line)}
                </p>
              ))}
            </Card>
          )}
          {facts && facts.database_models.length > 0 && (
            <Card title="Database models">
              {facts.database_models.map((m, i) => (
                <p key={i} className="text-sm">
                  {m.name} {link(m.path, m.line)}
                </p>
              ))}
            </Card>
          )}
        </div>
      </div>
      {open && <FileViewer repositoryId={id} file={open} onClose={() => setOpen(null)} />}
    </>
  );
}
