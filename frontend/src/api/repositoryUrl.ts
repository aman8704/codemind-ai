/**
 * Quick client-side check for a friendly error message.
 * This is not a security control: the backend validates the URL again.
 */
export function parseRepositoryUrl(input: string): { owner: string; name: string } | null {
  const match = /^https:\/\/github\.com\/([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))\/([A-Za-z0-9._-]{1,100}?)(?:\.git)?\/?$/.exec(
    input.trim(),
  );
  if (!match) return null;
  const [, owner, name] = match;
  if (name === "." || name === "..") return null;
  return { owner, name };
}
