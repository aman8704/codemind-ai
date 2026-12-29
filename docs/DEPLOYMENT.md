# Deployment

## Docker (local)

```bash
cp backend/.env.example backend/.env   # fill in the LLM settings
docker compose up --build
```

Open http://localhost:8010. With Ollama on the host, use
`CODEMIND_LLM_BASE_URL=http://host.docker.internal:11434/v1`.

## Render

1. Push the repository to GitHub.
2. In Render choose **New > Blueprint** and select it; `render.yaml` is picked up.
3. Enter `CODEMIND_LLM_API_KEY`, `CODEMIND_LLM_MODEL` and optionally `CODEMIND_GITHUB_TOKEN`.
4. Copy the generated `CODEMIND_API_TOKEN` from the service's environment page and enter it in
   the app under **Settings**.

Use at least a 2 GB instance. Test execution stays off: Render containers have no Docker daemon.

## PostgreSQL

Set `CODEMIND_DATABASE_URL=postgresql+psycopg://user:password@host:5432/dbname`. Migrations run on
container start. Providers often give a `postgresql://` URL: change the prefix.
The vector index still lives on disk in the data directory.

## Limits of this setup

Run **one instance**. The job queue, rate limiter and ChromaDB are in-process. To scale out, move
indexing to a worker queue, rate limits to Redis and Chroma to a server.
The access token is a single shared secret, not user accounts: everyone holding it sees every
repository and chat.
