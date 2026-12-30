# Learning journal

Notes on what each phase taught, one idea to a line, with the file where it
shows up. The "My notes" section at the end of each phase is yours.

## Phase 1: project skeleton and secrets

### Packaging and tools

- **`pyproject.toml` and `uv.lock`.** The first says what you want, such as
  `pytest>=9.2.0`. The second records exactly what you got. You edit the
  first; uv writes the second.
- **`.venv` and `uv run`.** The libraries live in `.venv/` inside the project.
  `uv run <command>` uses that folder, so there is nothing to activate.
- **The `src/` layout.** The package is installed into `.venv` as a link back
  to `src/ploutos/`, so tests import it the way real use does.
- **Three checks.** pytest asks whether the code behaves. ruff asks whether it
  has obvious mistakes. pyright asks whether the types agree.

### Settings (`config.py`)

- **One switch, three consequences.** Only the environment is a setting. The
  Plaid server, the secret's name and the database file are worked out from
  it, so they cannot disagree.
- **An enum.** A type with a fixed list of allowed values. Anything else stops
  the app.
- **Where a value comes from.** The shell wins, then `.env`, then the default.
- **Anchored paths.** Files are found from the project folder, not from
  wherever the command was started.

### Logging (`log.py`)

- **How a log line is made.** Code hands a message to a logger, a handler
  decides where it goes, and a formatter makes the final text.
- **Redact at the last step.** The formatter sees the finished line, including
  any error text, so that is where tokens are removed.
- **Matching by shape.** A regular expression describes what a Plaid token
  looks like and catches it wherever it appears.
- **Never name a file after a standard library module.** `logging.py` hid
  Python's own `logging` the moment a file in the package was run directly.

### Secrets (`keychain.py`, `leaks.py`)

- **The Keychain.** The encrypted store macOS keeps for passwords. An entry is
  a service, an account and a value.
- **A fake for tests.** A dictionary with the same methods as the real thing.
  The code under test cannot tell the difference.
- **`conftest.py` and `autouse`.** pytest loads `conftest.py` on its own. An
  autouse fixture applies to every test without being asked for.
- **Errors name the secret, never its value.**
- **Searching for a key without typing it.** The app reads the value from the
  Keychain itself and compares it with the files.

### The command line (`cli.py`)

- **An entry point.** One line in `pyproject.toml` connects the word `ploutos`
  to a Python object.
- **A thin layer.** The command reads input, calls a function elsewhere and
  prints the result.
- **Exit codes.** 0 for success, 1 for "that did not work", 2 for "I could not
  run that". Scripts read this number.
- **A hidden prompt.** A value typed there reaches neither the screen nor the
  shell history.

### The API (`api/app.py`)

- **An app and a server are two things.** FastAPI decides what to answer.
  Uvicorn listens for requests and hands them over.
- **`127.0.0.1`.** The address a computer uses to talk to itself. Nothing else
  on the network can reach a server listening there.
- **An app factory.** A function that builds the app, so a test can build one
  without starting a server.
- **A response model.** A class that describes the answer's shape. FastAPI
  turns it into JSON and documents it.

### Git habits

- **Ignore before you commit.** git remembers a file once it has seen it.
- **One step, one commit.** The message's first line says what kind of change
  it is; the body says why.
- **Scan before you commit.** `uv run ploutos secrets scan`.

### Worth trying

- Delete `.venv` and run `uv sync`. The environment rebuilds from the
  lockfile.
- Open Keychain Access and search for `ploutos`.
- Run `PLOUTOS_ENV=prod uv run ploutos secrets check` and read the one-line
  refusal.
- With `uv run ploutos serve` running, open the Mac's Wi-Fi address on port
  6900 from a phone. It is refused.

### My notes

- `__init__.py` file does two jobs: it marks a folder as a Python package and it is the code that runs when that package is first imported
- `uvicorn` is a web server for Python which listens in on a network port, collects the HTTP requests and hands it back to python. FastAPI app on it's own is only a set of Python functions such as `health()`
- Monkey patching means temporarily changing something a program relies on while it's running without editing its source code. pytest's `monkeypatch` does this for tests and automatically undoes every change when the test ends.
  - `autouse=True` runs this for every test in the file without each one asking for it
  - `raising=False` means "don't complain if the variable wasn't set"

