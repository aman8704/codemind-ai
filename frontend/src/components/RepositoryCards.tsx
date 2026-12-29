import { useEffect } from "react";
import { Link } from "react-router";

import { api, type Repository } from "../api/client";
import { useAsync } from "../api/useAsync";
import { FEATURES } from "./features";
import { Icon } from "./icons";

export const isBusy = (repository: Repository) =>
  !["ready", "failed"].includes(repository.status);

/** The repository list, refreshed while anything is still being indexed. */
export function useRepositories() {
  const repositories = useAsync(api.repositories, []);
  useEffect(() => {
    if (!repositories.data?.some(isBusy) && !repositories.error) return;
    const timer = setTimeout(repositories.reload, 2000);
    return () => clearTimeout(timer);
  }, [repositories.data, repositories.error]);
  return repositories;
}

const STATUS: Record<Repository["status"], string> = {
  pending: "border-line text-muted",
  ingesting: "border-warn text-warn",
  indexing: "border-warn text-warn",
  ready: "border-accent text-accent",
  failed: "border-danger text-danger",
};

interface Props {
  repositories: Repository[];
  /** When set, a ready card opens this feature; otherwise the card offers all of them. */
  feature?: string;
  highlight?: string;
}

export function RepositoryCards({ repositories, feature, highlight }: Props) {
  return (
    <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {repositories.map((repository) => {
        const ready = repository.status === "ready";
        const base = `/repositories/${repository.id}`;
        const target = ready && feature ? `${base}/${feature}` : base;
        const languages = Object.keys(repository.languages).slice(0, 3);
        return (
          <li
            key={repository.id}
            className={`flex min-w-0 flex-col rounded-2xl border bg-surface p-5 shadow-sm transition hover:-translate-y-1 hover:border-accent hover:shadow-lg ${
              highlight === repository.id ? "border-accent ring-3 ring-accent/20" : "border-line"
            }`}
          >
            <div className="flex items-start justify-between gap-3">
              <Link to={target} className="min-w-0 hover:underline">
                <span className="block text-xs break-all text-muted">{repository.owner}</span>
                <span className="block font-semibold break-all text-ink">{repository.name}</span>
              </Link>
              <span className={`rounded-full border px-2 py-0.5 text-xs ${STATUS[repository.status]}`}>
                {repository.status}
              </span>
            </div>
            <p className="mt-2 line-clamp-3 text-sm text-muted">
              {repository.error_message ?? repository.description ?? "No description."}
            </p>
            <p className="mt-3 text-xs text-muted">
              {[...languages, `${repository.file_count} files`].join(" · ")}
            </p>
            {isBusy(repository) && <progress className="mt-3 w-full accent-emerald-500" />}
            <div className="mt-auto pt-4">
              {feature ? (
                ready && (
                  <Link to={target} className="text-sm font-semibold text-accent hover:underline">
                    Select →
                  </Link>
                )
              ) : (
                <div className="flex flex-wrap gap-2 border-t border-line pt-3">
                  <Link to={base} className="text-sm font-semibold text-accent hover:underline">
                    Open
                  </Link>
                  {ready &&
                    FEATURES.map((item) => (
                      <Link
                        key={item.path}
                        to={`${base}/${item.path}`}
                        title={item.label}
                        aria-label={`${item.label}: ${repository.name}`}
                        className="rounded-md p-1 text-muted hover:bg-raised hover:text-accent"
                      >
                        <Icon name={item.icon} />
                      </Link>
                    ))}
                </div>
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
