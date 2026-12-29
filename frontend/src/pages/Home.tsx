import { Link, useNavigate } from "react-router";

import { api } from "../api/client";
import { useAsync } from "../api/useAsync";
import { AnalyzeForm } from "../components/AnalyzeForm";
import { Icon, type IconName } from "../components/icons";
import { Typewriter } from "../components/Typewriter";
import { ErrorText } from "../components/ui";

const PHRASES = [
  "Ask your codebase anything",
  "Find bugs and security issues",
  "Generate documentation",
  "Write unit tests with AI",
];

const STEPS = [
  ["Paste a link", "Give it the address of any public GitHub repository."],
  [
    "It reads the code",
    "Files are downloaded and split into functions and classes. Secrets and build folders are skipped, and the code is never run.",
  ],
  [
    "It builds an index",
    "Each piece becomes an embedding stored in a vector database, so it can be searched by meaning.",
  ],
  [
    "You ask and explore",
    "The most relevant code goes to an AI model, which answers with file and line references you can open.",
  ],
];

const FEATURES: [IconName, string, string][] = [
  ["chat", "Chat with code", "Plain-language questions, answered with sources."],
  ["dashboard", "Architecture map", "Entry points, endpoints, models and a dependency diagram."],
  ["review", "Code review", "Static analysis findings, kept apart from AI suggestions."],
  ["docs", "Documentation", "README, API docs and onboarding guides."],
  ["tests", "Unit tests", "pytest files to review, then run in an isolated sandbox."],
];

const delay = (step: number) => ({ animationDelay: `${step * 0.12}s` });

export function Home() {
  const navigate = useNavigate();
  const recent = useAsync(api.repositories, []);

  return (
    <div className="mx-auto max-w-5xl space-y-16 pt-4 pb-6 md:pt-10">
      <section className="fade-up text-center">
        <p className="mx-auto inline-block rounded-full border border-line bg-surface px-4 py-1 text-xs font-medium text-muted">
          AI-powered GitHub Repository Analyzer
        </p>
        <h1 className="mt-5 text-4xl font-extrabold tracking-tight text-ink md:text-6xl">
          Understand any codebase with <span className="gradient-text">CodeMind AI</span>
        </h1>
        <p className="mt-5 min-h-16 font-mono text-lg text-accent md:min-h-8 md:text-2xl">
          <Typewriter phrases={PHRASES} />
        </p>
        <div className="mt-6">
          <AnalyzeForm
            onAdded={(repository) => navigate("/dashboard", { state: { added: repository.id } })}
          />
          <ErrorText message={recent.error} />
        </div>
      </section>

      <section aria-labelledby="what" className="fade-up mx-auto max-w-3xl text-center" style={delay(1)}>
        <h2 id="what" className="text-2xl font-bold text-ink">
          What is it?
        </h2>
        <p className="mt-3 leading-relaxed">
          CodeMind AI is a developer tool that reads a GitHub repository and lets you talk to it.
          Instead of opening files one by one, ask where login is handled or how the database is
          used, and get an answer that points to the exact lines. AI can be wrong, so check the
          sources it shows.
        </p>
      </section>

      <section aria-labelledby="how">
        <h2 id="how" className="text-center text-2xl font-bold text-ink">
          How does it work?
        </h2>
        <ol className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map(([title, text], index) => (
            <li
              key={title}
              style={delay(index + 2)}
              className="fade-up rounded-2xl border border-line bg-surface p-5 shadow-sm transition hover:-translate-y-1 hover:border-accent hover:shadow-lg"
            >
              <span className="grid size-9 place-items-center rounded-full bg-linear-to-br from-emerald-400 to-indigo-500 font-bold text-white">
                {index + 1}
              </span>
              <h3 className="mt-3 font-semibold text-ink">{title}</h3>
              <p className="mt-1 text-sm text-muted">{text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="features">
        <h2 id="features" className="text-center text-2xl font-bold text-ink">
          What you can do
        </h2>
        <ul className="mt-6 flex flex-wrap justify-center gap-4">
          {FEATURES.map(([icon, title, text], index) => (
            <li
              key={title}
              style={delay(index + 3)}
              className="fade-up w-full rounded-2xl border border-line bg-surface p-5 shadow-sm transition hover:-translate-y-1 hover:border-accent sm:w-[calc(50%-0.5rem)] lg:w-[calc(33.333%-0.75rem)]"
            >
              <Icon name={icon} className="size-6 text-accent" />
              <h3 className="mt-3 font-semibold text-ink">{title}</h3>
              <p className="mt-1 text-sm text-muted">{text}</p>
            </li>
          ))}
        </ul>
      </section>

      {recent.data && recent.data.length > 0 && (
        <section aria-labelledby="recent" className="mx-auto max-w-2xl">
          <h2 id="recent" className="text-center text-2xl font-bold text-ink">
            Your repositories
          </h2>
          <ul className="mt-6 divide-y divide-line overflow-hidden rounded-2xl border border-line bg-surface">
            {recent.data.slice(0, 8).map((repository) => (
              <li key={repository.id}>
                <Link
                  to={`/repositories/${repository.id}`}
                  className="flex justify-between gap-3 px-5 py-3 text-sm transition hover:bg-raised"
                >
                  <span className="font-mono break-all">
                    {repository.owner}/{repository.name}
                  </span>
                  <span className="text-muted">{repository.status}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
