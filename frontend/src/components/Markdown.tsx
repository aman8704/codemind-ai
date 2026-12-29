import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { Mermaid } from "./Mermaid";

/** Renders untrusted Markdown: raw HTML is not interpreted and images are not loaded. */
export function Markdown({ children }: { children: string }) {
  return (
    <div className="markdown text-sm leading-relaxed break-words">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          img: ({ alt }) => <span>[image: {alt}]</span>,
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noreferrer noopener">
              {children}
            </a>
          ),
          code: ({ className, children }) =>
            className === "language-mermaid" ? (
              <Mermaid chart={String(children)} />
            ) : (
              <code className={className}>{children}</code>
            ),
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
