# Immigration Law Updates Tracker

This repository provides a small command line utility and lightweight web
interface that aggregate recent developments in U.S. immigration law,
including:

* Executive Office for Immigration Review (EOIR) policy memos
* U.S. Citizenship and Immigration Services (USCIS) newsroom updates
* Federal Register notices that mention immigration topics
* A local list of Board of Immigration Appeals precedent decisions

The tool consolidates these sources and keeps track of which items have
already been seen so that subsequent runs only display new material.

## Installation

### Option A: Run the bundled installer (recommended for non-technical users)

1. Download the latest release zip archive and extract it to a convenient
   folder such as your desktop or documents directory.
2. Double-click `install_app.py` inside the extracted folder (or run
   `python install_app.py --start-dashboard` from a terminal). The script
   sets up a private `.immigration_updates_env` virtual environment,
   installs the package, and optionally launches the dashboard for you.
3. After the installer completes you will find two launchers inside the
   `.immigration_updates_env/bin` (macOS/Linux) or
   `.immigration_updates_env\Scripts` (Windows) folder:
   * `immigration-updates` – runs the command-line fetcher
   * `immigration-updates-web` – starts the twice-daily refreshing dashboard

You can create shortcuts to those launchers so future runs are a
double-click away. Re-run `install_app.py` whenever you download an
updated release to upgrade the environment in-place.

### Option B: Install via `pip`

If you are comfortable with the terminal, install the package directly:

```bash
pip install immigration-law-updates[web]
```

The optional `[web]` extra adds Flask for the development server; omit it
to rely solely on the built-in standard-library server. Installing from a
checked-out copy of this repository works the same way:

```bash
pip install .[web]
```

Ensure the host machine can reach the tracked RSS feeds—some networks may
require proxy configuration to access `justice.gov` or `uscis.gov`.

## Usage

Run the CLI from the repository root:

```bash
python -m immigration_updates --since 14 --max-items 5
```

The command above fetches new items from each source, restricts results
to the last 14 days, and displays at most 5 entries per source. A JSON
representation of the same information can be obtained with:

```bash
python -m immigration_updates --json
```

By default, the tool stores a `.immigration_updates_state.json` file in
the current working directory to remember which documents have already
been reported. Use `--no-state` to disable this behavior or `--state-file`
to customize the location of the file.

### Selecting sources

You can specify one or more sources to poll:

```bash
python -m immigration_updates --sources uscis federal_register
```

The available source keys are:

* `uscis` – [USCIS newsroom](https://www.uscis.gov/newsroom) ([RSS feed](https://www.uscis.gov/newsroom/rss-feed/all-news))
* `eoir_policy` – [EOIR policy manual updates](https://www.justice.gov/eoir/policy-manual/volume-1/part-ii) ([RSS feed](https://www.justice.gov/eoir/page/rss.xml?path=/eoir-operating-policies-and-procedures-memoranda))
* `federal_register` – [Federal Register search for “immigration”](https://www.federalregister.gov/documents/search?conditions%5Bterm%5D=immigration) ([RSS feed](https://www.federalregister.gov/documents/search.rss?conditions%5Bterm%5D=immigration))
* `bia_precedent` – [Board of Immigration Appeals precedent decisions](https://www.justice.gov/eoir/precedent-decisions) loaded from the bundled `immigration_updates/data/extracted_pdf_links.txt` list

The CLI and web dashboard display the official source URL alongside each section so you can quickly verify where every update originated.

## Error handling

If any source fails to fetch (for example, because of HTTP 403 errors),
the tool captures the exception and surfaces a readable error message
without aborting the entire run. The command exits with a non-zero status
when at least one source reports an error so that it can be monitored in
a scheduled job.

## Web dashboard

Launch the dashboard with Flask's development server (if Flask is
installed):

```bash
export FLASK_APP=immigration_updates.web:create_app
flask run --debug
```

The interface shows the newest items from each source, hides documents
you have already seen, and exposes a **Fetch Latest Updates** button for
on-demand refreshes. A background worker automatically runs the same
fetch process twice per day so you can leave the app open and monitor new
entries as they are published. JSON output of the cached results is
available at `/api/updates`.

If Flask cannot be installed in your environment, the module includes a
fallback HTTP server that requires no external dependencies:

```bash
python -m immigration_updates.web --host 127.0.0.1 --port 8000
```

The fallback server uses the same update logic and twice-daily refresh
loop. The UI is rendered server-side with standard library utilities, so
all functionality remains available even without Flask.

## Packaging for distribution

Maintainers can produce installable artifacts using the standard Python
packaging toolchain. From the project root:

```bash
python -m pip install --upgrade build
python -m build
```

The command creates wheel and source archives in the `dist/` directory
that you can upload to a release or a private package index. End users
who download the wheel can install it directly with `pip install <wheel>`
and immediately access the `immigration-updates` and
`immigration-updates-web` entry points.

## Extending

The `immigration_updates.sources` module defines a simple base class for
update sources. Additional scrapers can be registered by extending
`BaseSource` and adding them to the `DEFAULT_SOURCES` mapping.
