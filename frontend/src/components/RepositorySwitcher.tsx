import { useNavigate } from "react-router";

import { api } from "../api/client";
import { useAsync } from "../api/useAsync";
import { inputClass } from "./ui";

/** Changes the project while staying on the same feature. */
export function RepositorySwitcher({ id, section }: { id: string; section: string }) {
  const repositories = useAsync(api.repositories, [id]);
  const navigate = useNavigate();
  return (
    <div className="mx-auto mb-5 flex max-w-6xl flex-wrap items-center gap-2">
      <label htmlFor="project" className="text-sm text-muted">
        Project
      </label>
      <select
        id="project"
        value={id}
        onChange={(event) => navigate(`/repositories/${event.target.value}/${section}`)}
        className={`max-w-full font-mono ${inputClass}`}
      >
        {repositories.data?.map((r) => (
          <option key={r.id} value={r.id} disabled={!!section && r.status !== "ready"}>
            {r.owner}/{r.name}
            {r.status === "ready" ? "" : ` (${r.status})`}
          </option>
        ))}
      </select>
    </div>
  );
}
