import { Link } from "react-router";

export function NotFound() {
  return (
    <div>
      <h1 className="text-2xl font-semibold text-ink">Page not found</h1>
      <Link to="/" className="mt-3 inline-block text-accent hover:underline">
        Back to home
      </Link>
    </div>
  );
}
