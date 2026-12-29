import { useState } from "react";
import { Link } from "react-router";

import { api, getToken, setToken } from "../api/client";
import { useAsync } from "../api/useAsync";
import { Button, Card, ErrorText, inputClass, Page } from "../components/ui";

export function Settings() {
  const config = useAsync(api.config, []);
  const repositories = useAsync(api.repositories, []);
  const [token, setValue] = useState(getToken);
  const [error, setError] = useState<string | null>(null);
  const data = config.data;

  function saveToken() {
    setToken(token.trim());
    config.reload();
    repositories.reload();
  }

  async function remove(id: string, name: string) {
    if (!window.confirm(`Delete ${name} with its index, chats and reports?`)) return;
    try {
      await api.remove(id);
      repositories.reload();
    } catch (reason) {
      setError((reason as Error).message);
    }
  }

  const groups: [string, [string, string][]][] = data
    ? [
        [
          "LLM",
          [
            ["Status", data.llm_configured ? "configured" : "not configured"],
            ["Base URL", data.llm_base_url],
            ["Model", data.llm_model || "not set"],
            ["API key", data.llm_api_key_configured ? "set" : "not set"],
          ],
        ],
        ["Embeddings", [["Model", data.embedding_model]]],
        [
          "Server",
          [
            ["GitHub token", data.github_token_configured ? "set" : "not set"],
            ["Test execution", data.test_execution_enabled ? "enabled" : "disabled"],
          ],
        ],
      ]
    : [];

  return (
    <Page title="Settings">
      <p className="text-sm text-muted">
        LLM and embedding settings are read from <code>backend/.env</code> so keys never reach the
        browser. Restart the API after changing them.
      </p>
      <ErrorText message={error ?? config.error ?? repositories.error} />
      {groups.map(([title, rows]) => (
        <Card key={title} title={title}>
          <dl>
            {rows.map(([label, value]) => (
              <div key={label} className="flex flex-wrap justify-between gap-2 py-1 text-sm">
                <dt className="text-muted">{label}</dt>
                <dd className="font-mono break-all">{value}</dd>
              </div>
            ))}
          </dl>
        </Card>
      ))}
      <Card title="Access token (only if the server requires one)">
        <div className="flex flex-wrap gap-2">
          <input
            type="password"
            aria-label="Access token"
            value={token}
            onChange={(e) => setValue(e.target.value)}
            className={`min-w-0 flex-1 ${inputClass}`}
          />
          <Button onClick={saveToken}>Save for this tab</Button>
        </div>
      </Card>
      <Card title="Repositories">
        {repositories.data?.length === 0 && <p className="text-sm text-muted">None yet.</p>}
        <ul className="divide-y divide-line">
          {repositories.data?.map((r) => (
            <li key={r.id} className="flex justify-between gap-3 py-2 text-sm">
              <Link to={`/repositories/${r.id}`} className="font-mono break-all hover:underline">
                {r.owner}/{r.name}
              </Link>
              <button
                type="button"
                onClick={() => remove(r.id, `${r.owner}/${r.name}`)}
                className="text-danger hover:underline"
              >
                Delete
              </button>
            </li>
          ))}
        </ul>
      </Card>
    </Page>
  );
}
