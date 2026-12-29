import { useState } from "react";
import { useParams } from "react-router";

import { api, type GeneratedTest } from "../api/client";
import { useAsync } from "../api/useAsync";
import { Markdown } from "../components/Markdown";
import { Button, Card, ErrorText, inputClass, Page } from "../components/ui";

export function Tests() {
  const { repositoryId = "" } = useParams();
  return <TestsPage key={repositoryId} repositoryId={repositoryId} />;
}

function TestsPage({ repositoryId }: { repositoryId: string }) {
  const files = useAsync(() => api.files(repositoryId), [repositoryId]);
  const config = useAsync(api.config, []);
  const [path, setPath] = useState("");
  const [symbol, setSymbol] = useState("");
  const symbols = useAsync(
    () => (path ? api.symbols(repositoryId, path) : Promise.resolve([])),
    [repositoryId, path],
  );
  const [test, setTest] = useState<GeneratedTest | null>(null);
  const [reviewed, setReviewed] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function act(label: string, work: () => Promise<GeneratedTest>) {
    setBusy(label);
    setError(null);
    try {
      const result = await work();
      setTest((old) => ({ ...result, notes: result.notes || old?.notes || "" }));
    } catch (reason) {
      setError((reason as Error).message);
    }
    setBusy("");
  }

  function generate() {
    setTest(null);
    setReviewed(false);
    void act("generate", () => api.generateTests(repositoryId, path, symbol));
  }

  return (
    <Page title="Unit Tests">
      <div className="flex flex-wrap gap-2">
        <select
          aria-label="Python file"
          value={path}
          onChange={(e) => {
            setPath(e.target.value);
            setSymbol("");
          }}
          className={`max-w-full ${inputClass}`}
        >
          <option value="">Choose a Python file</option>
          {files.data?.filter((f) => f.path.endsWith(".py")).map((f) => (
            <option key={f.path}>{f.path}</option>
          ))}
        </select>
        <select
          aria-label="Function or class"
          value={symbol}
          onChange={(e) => setSymbol(e.target.value)}
          className={`max-w-full ${inputClass}`}
        >
          <option value="">Choose a function or class</option>
          {symbols.data?.map((s) => (
            <option key={`${s.name}:${s.start_line}`} value={s.name}>
              {s.name} ({s.kind})
            </option>
          ))}
        </select>
        <Button onClick={generate} disabled={!symbol || busy !== ""}>
          {busy === "generate" ? "Generating…" : "Generate tests"}
        </Button>
      </div>
      {files.data && !files.data.some((f) => f.path.endsWith(".py")) && (
        <p className="rounded-lg border border-line bg-surface p-4 text-sm">
          This project has no Python files. Test generation works only for Python; choose another
          project above. Chat, review and documentation still work here.
        </p>
      )}
      <ErrorText message={error ?? files.error ?? symbols.error} />
      {test && (
        <>
          <Card title={`Generated for ${test.symbol}: review before running`}>
            <p className="mb-3 text-xs text-warn">
              AI-written tests can expect the wrong values. A failure may be a bug in the test.
            </p>
            <pre className="max-h-[30rem] overflow-auto text-xs">{test.code}</pre>
            {test.notes && <Markdown>{test.notes}</Markdown>}
          </Card>
          {config.data?.test_execution_enabled ? (
            <div className="flex flex-wrap items-center gap-4">
              <label className="flex gap-2 text-sm">
                <input type="checkbox" checked={reviewed} onChange={() => setReviewed(!reviewed)} />I
                have reviewed this code
              </label>
              <Button
                onClick={() => act("run", () => api.runTests(repositoryId, test))}
                disabled={!reviewed || busy !== ""}
              >
                {busy === "run" ? "Running…" : "Run in sandbox"}
              </Button>
              <span className="text-xs text-muted">
                Docker, no network. Only Python files and pytest: third-party packages are absent.
              </span>
            </div>
          ) : (
            <p className="text-sm text-muted">Test execution is disabled on this server.</p>
          )}
          {test.run_status && (
            <Card title={`Result: ${test.run_status}`}>
              <pre className="max-h-80 overflow-auto text-xs">{test.run_output}</pre>
            </Card>
          )}
        </>
      )}
    </Page>
  );
}
