export interface TreeNode {
  name: string;
  path: string;
  children?: TreeNode[];
}

/** Turns flat file paths into a folder tree: folders first, then files, alphabetically. */
export function buildTree(paths: string[]): TreeNode[] {
  const root: TreeNode[] = [];
  for (const path of paths) {
    let level = root;
    const parts = path.split("/");
    parts.forEach((name, index) => {
      const isFile = index === parts.length - 1;
      let node = level.find((n) => n.name === name && !n.children === isFile);
      if (!node) {
        node = { name, path: parts.slice(0, index + 1).join("/") };
        if (!isFile) node.children = [];
        level.push(node);
      }
      level = node.children ?? [];
    });
  }
  const sort = (nodes: TreeNode[]) => {
    nodes.sort(
      (a, b) => Number(!a.children) - Number(!b.children) || a.name.localeCompare(b.name),
    );
    nodes.forEach((n) => n.children && sort(n.children));
  };
  sort(root);
  return root;
}
