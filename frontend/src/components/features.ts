import type { IconName } from "./icons";

/** Features that work on one selected repository. */
export const FEATURES: { path: string; label: string; icon: IconName }[] = [
  { path: "chat", label: "AI Chat", icon: "chat" },
  { path: "review", label: "Code Review", icon: "review" },
  { path: "documentation", label: "Documentation", icon: "docs" },
  { path: "tests", label: "Unit Tests", icon: "tests" },
];
