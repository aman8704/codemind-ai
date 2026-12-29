import { useLocation, useNavigate } from "react-router";

import { AnalyzeForm } from "../components/AnalyzeForm";
import { RepositoryCards, useRepositories } from "../components/RepositoryCards";
import { ErrorText, Page } from "../components/ui";

/** The Dashboard: add a repository by link and see every one as a card. */
export function Repositories() {
  const repositories = useRepositories();
  const navigate = useNavigate();
  const added = (useLocation().state as { added?: string } | null)?.added;

  return (
    <Page title="Dashboard">
      <p className="text-muted">Paste a GitHub link to add a project.</p>
      <AnalyzeForm
        onAdded={(repository) => {
          navigate("/dashboard", { replace: true, state: { added: repository.id } });
          repositories.reload();
        }}
      />
      <ErrorText message={repositories.error} />
      {repositories.data?.length === 0 && (
        <p className="text-center text-sm text-muted">No repositories yet.</p>
      )}
      <RepositoryCards repositories={repositories.data ?? []} highlight={added} />
    </Page>
  );
}
