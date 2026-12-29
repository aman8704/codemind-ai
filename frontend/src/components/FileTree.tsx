import type { TreeNode } from "../api/tree";

export function FileTree({ nodes, onOpen }: { nodes: TreeNode[]; onOpen: (path: string) => void }) {
  return (
    <ul className="font-mono text-xs">
      {nodes.map((node) =>
        node.children ? (
          <li key={`d:${node.path}`}>
            <details>
              <summary className="cursor-pointer py-1 text-body">{node.name}/</summary>
              <div className="ml-3 border-l border-line pl-2">
                <FileTree nodes={node.children} onOpen={onOpen} />
              </div>
            </details>
          </li>
        ) : (
          <li key={node.path}>
            <button
              type="button"
              onClick={() => onOpen(node.path)}
              className="py-1 text-left break-all text-muted hover:text-accent"
            >
              {node.name}
            </button>
          </li>
        ),
      )}
    </ul>
  );
}
