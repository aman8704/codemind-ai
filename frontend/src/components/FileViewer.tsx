import { useEffect, useRef } from "react";

import { api } from "../api/client";
import { useAsync } from "../api/useAsync";
import { ErrorText } from "./ui";

export interface FileRef {
  path: string;
  start?: number;
  end?: number;
}

interface Props {
  repositoryId: string;
  file: FileRef;
  onClose: () => void;
}

export function FileViewer({ repositoryId, file, onClose }: Props) {
  const { data, error } = useAsync(
    () => api.content(repositoryId, file.path),
    [repositoryId, file.path],
  );
  const target = useRef<HTMLDivElement>(null);

  useEffect(() => {
    target.current?.scrollIntoView({ block: "center" });
  }, [data, file.start]);

  useEffect(() => {
    const close = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onClose]);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={file.path}
      className="fixed inset-0 z-20 flex justify-end bg-black/60"
      onClick={onClose}
    >
      <div
        className="flex h-full w-full max-w-3xl flex-col border-l border-line bg-base"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
          <h2 className="font-mono text-sm break-all text-ink">{file.path}</h2>
          <button type="button" onClick={onClose} className="text-sm text-muted hover:text-ink">
            Close
          </button>
        </header>
        <div className="flex-1 overflow-auto py-2 font-mono text-xs">
          <div className="px-4">
            <ErrorText message={error} />
          </div>
          {data?.content.split("\n").map((line, index) => {
            const number = index + 1;
            const marked =
              file.start !== undefined && number >= file.start && number <= (file.end ?? file.start);
            return (
              <div
                key={number}
                ref={number === file.start ? target : undefined}
                className={`flex ${marked ? "bg-emerald-500/15" : ""}`}
              >
                <span className="w-12 shrink-0 pr-3 text-right text-muted/70 select-none">
                  {number}
                </span>
                <span className="whitespace-pre">{line}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
