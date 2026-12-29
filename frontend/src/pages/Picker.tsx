import { Link } from "react-router";

import { RepositoryCards, useRepositories } from "../components/RepositoryCards";
import { ErrorText, Page } from "../components/ui";

const HINTS: Record<string, string> = {
  chat: "Select a repository to chat with.",
  review: "Select a repository to review.",
  documentation: "Select a repository to document.",
  tests: "Select a repository to write tests for. Test generation supports Python files.",
};

export function Picker({ feature, title }: { feature: string; title: string }) {
  const repositories = useRepositories();
  return (
    <Page title={title}>
      <p className="text-muted">{HINTS[feature]}</p>
      <ErrorText message={repositories.error} />
      {repositories.data?.length === 0 && (
        <p className="text-sm">
          No repositories yet.{" "}
          <Link to="/dashboard" className="text-accent hover:underline">
            Add one on the Dashboard
          </Link>
          .
        </p>
      )}
      <RepositoryCards repositories={repositories.data ?? []} feature={feature} />
    </Page>
  );
}
