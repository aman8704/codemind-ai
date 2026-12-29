import { describe, expect, it } from "vitest";

import { buildTree } from "./tree";

describe("buildTree", () => {
  it("nests folders and lists them before files", () => {
    const tree = buildTree(["z.py", "app/main.py", "app/db/a.py"]);

    expect(tree.map((n) => n.name)).toEqual(["app", "z.py"]);
    expect(tree[0].children?.map((n) => n.path)).toEqual(["app/db", "app/main.py"]);
  });
});
