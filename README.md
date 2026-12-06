# tools.linked.archi

The source of [tools.linked.archi](https://tools.linked.archi/): what each Linked.Archi tool and package is for,
who uses it, and which versions each release uses.

## How it works

- **`catalogue.yml`** holds what is written by hand: each tool's and package's purpose, links and users.
- **`scripts/generate.py`** reads the latest versions on npm, the latest releases on GitHub and the manifests at each
  release's tag, then writes the tool pages (`docs/tools/`) and the tables (`generated/`). Neither is kept in
  Git, so the site never shows a version someone typed.
- **MkDocs Material** builds the site. `docs/index.md`, `docs/packages.md` and `docs/compatibility.md` are written by
  hand and include the generated tables.

## Build

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/generate.py
.venv/bin/mkdocs serve          # or: .venv/bin/mkdocs build --strict
```

`GITHUB_TOKEN` raises GitHub's rate limit for the generator.

## Adding a tool or a package

Add it to `catalogue.yml`. A tool also gets its `tools/<id>.md` line in the `nav` of `mkdocs.yml`. The generator
stops with an error when the catalogue names something it does not hold.

## Publishing

`.github/workflows/pages.yml` builds the site on every push to `master`, every Monday and by hand, and deploys it to
GitHub Pages at tools.linked.archi. A pull request is built, not deployed.

A self-hosted GoatCounter (`stats-tools.linked.archi`) counts page views, cookie-free and without personal data, on
tools.linked.archi only.

## Licence

[Apache License 2.0](LICENSE).
