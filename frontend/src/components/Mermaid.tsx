import { useEffect, useId, useState } from "react";

import { useDarkMode } from "../api/theme";

export function Mermaid({ chart }: { chart: string }) {
  const id = `m${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
  const [svg, setSvg] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const dark = useDarkMode();

  useEffect(() => {
    let current = true;
    setFailed(false);
    import("mermaid")
      .then(async ({ default: mermaid }) => {
        // "strict" escapes labels and disables click handlers from diagram text.
        mermaid.initialize({ startOnLoad: false, theme: dark ? "dark" : "default", securityLevel: "strict" });
        const result = await mermaid.render(id, chart);
        if (current) setSvg(result.svg);
      })
      .catch(() => current && setFailed(true));
    return () => {
      current = false;
    };
  }, [chart, id, dark]);

  if (failed || !svg) return <pre className="overflow-x-auto">{chart}</pre>;
  return <div className="overflow-x-auto" dangerouslySetInnerHTML={{ __html: svg }} />;
}
