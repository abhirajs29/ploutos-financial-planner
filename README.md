# Ploutos

A personal finance tracker built on the Plaid API. It runs on one Mac, for one
person, and will keep its data in a local SQLite file.

It is also a learning project, built in small phases. [PLAN.md](PLAN.md) holds
the design, and [docs/journal.md](docs/journal.md) holds notes on what each
phase taught.

## Status

Phase 1 is done: the project skeleton, settings, logging, secret storage, the
command line and a first API endpoint. Nothing talks to Plaid yet, and there
is no database yet.

## Requirements

- macOS, for the Keychain.
- [uv](https://docs.astral.sh/uv/), which manages Python 3.14 and the libraries.
- A Plaid account, for its client id and Sandbox secret.

## Setup

```bash
uv sync
uv run ploutos secrets set plaid_client_id
uv run ploutos secrets set plaid_secret_sandbox
uv run ploutos secrets check
```

`secrets set` asks for the value and hides what you type. Paste the key at
that prompt and nowhere else.

## Commands

| Command | What it does |
|---|---|
| `uv run ploutos --help` | Lists the commands |
| `uv run ploutos secrets set <name>` | Stores one secret in the Keychain |
| `uv run ploutos secrets check` | Reports which secrets are stored, without showing them |
| `uv run ploutos secrets scan` | Checks that no stored secret sits in a file git could commit |
| `uv run ploutos serve` | Starts the API on `127.0.0.1:6900` |

With the server running, `http://127.0.0.1:6900/health` reports the
environment and `http://127.0.0.1:6900/docs` describes the API.

## Settings

There is one setting, `PLOUTOS_ENV`. It is `sandbox` (the default) or
`production`, and it picks the Plaid server, the Plaid secret and the database
file together. Set it in the shell for one command, or copy `.env.example` to
`.env` to keep it.

## Rules this project keeps

- **No secret in a file.** Keys live in the macOS Keychain. `.env` holds
  settings only.
- **Sandbox unless told otherwise.** Real bank data needs
  `PLOUTOS_ENV=production`, set on purpose.
- **The API answers this Mac only.** It listens on `127.0.0.1` and has no
  option to listen anywhere else.
- **No Plaid token in a log line.** Anything shaped like one is replaced with
  `[redacted]` before the line is written.

## Development

```bash
uv run pytest
uv run ruff check
uv run pyright
```

All three pass before a commit. Commit messages follow
[docs/commit-conventions.md](docs/commit-conventions.md).

## Layout

```text
src/ploutos/
  config.py     settings and the environment switch
  log.py        log setup and token redaction
  keychain.py   secrets in the macOS Keychain
  leaks.py      the file search behind "secrets scan"
  cli.py        the ploutos command
  api/app.py    the FastAPI app
tests/          one test file for each module
docs/           commit conventions and the learning journal
```
