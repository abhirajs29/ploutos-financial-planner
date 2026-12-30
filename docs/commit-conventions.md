# Commit conventions

Commit messages in this repository follow
[Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/).

## Format

```text
<type>(<scope>): <description>

<body>
```

The type and the description are required. The scope and the body are optional.

## Types

| Type | Use it when the commit |
|---|---|
| `feat` | adds something the program can now do |
| `fix` | corrects behaviour that was wrong |
| `refactor` | restructures code without changing what it does |
| `perf` | makes something faster without changing what it does |
| `test` | adds or corrects tests only |
| `docs` | changes documentation only |
| `build` | changes packaging or dependencies: `pyproject.toml`, `uv.lock` |
| `ci` | changes automated checks that run on a server, such as GitHub Actions |
| `style` | changes formatting only |
| `chore` | does housekeeping that fits no other type, such as `.gitignore` |
| `revert` | undoes an earlier commit |

A commit that fits two types is usually two commits.

## Scope

The scope is the module or folder under `src/ploutos/` that the commit changes:
`config`, `logging`, `secrets`, `cli`, `api`, `db`, `repo`, `plaid`, `services`.
Leave the scope out when the change spans the project.

## Description

- It starts in lower case.
- It is an instruction: "add", not "added" or "adds".
- It has no full stop at the end.
- The whole first line fits in 72 characters.

## Body

- It comes after one blank line.
- It says why the change was made. The diff already shows what changed.
- Its lines wrap at 72 characters.

## Examples

```text
build: create the ploutos package with uv
feat(config): add settings and the environment switch
feat(logging): redact Plaid tokens in log lines
fix(db): reject an account that points at a missing item
docs: add README and learning journal
```

## Before committing

- `uv run pytest`, `uv run ruff check` and `uv run pyright` all pass.
- `git status` lists only files you mean to commit. No database, backup or
  `.env` file is among them.
- The commit covers one step. An unrelated change goes in its own commit.

## Not used here

- Ticket IDs in the subject. This project has no tracker.
- An automatic message linter. The convention is kept by habit.
