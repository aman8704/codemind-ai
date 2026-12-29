import { describe, expect, it } from "vitest";

import { parseRepositoryUrl } from "./repositoryUrl";

describe("parseRepositoryUrl", () => {
  it.each([
    "https://github.com/fastapi/fastapi",
    "https://github.com/fastapi/fastapi/",
    "  https://github.com/fastapi/fastapi.git  ",
  ])("accepts %s", (url) => {
    expect(parseRepositoryUrl(url)).toEqual({ owner: "fastapi", name: "fastapi" });
  });

  it.each([
    "",
    "http://github.com/a/b",
    "https://gitlab.com/a/b",
    "https://github.com.evil.com/a/b",
    "https://user@github.com/a/b",
    "https://github.com/a",
    "https://github.com/a/..",
    "https://github.com/a/b/tree/main",
    "https://github.com/a/b?x=1",
  ])("rejects %s", (url) => {
    expect(parseRepositoryUrl(url)).toBeNull();
  });
});
