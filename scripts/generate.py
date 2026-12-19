#!/usr/bin/env python3
"""Writes tools.linked.archi's generated pages from catalogue.yml and from what npm and GitHub publish.

Run it before `mkdocs build`: the tool pages (docs/tools/) and the tables and lists in generated/ are its output,
and neither is kept in Git. It reads each package's latest version on npm and each tool's latest release on GitHub,
then the manifests at that release's tag, so the versions on the site are the published ones. It stops with an
error, and writes nothing, when the catalogue refers to something it does not hold, when the menu in mkdocs.yml
does not list the tools by the catalogue's categories, or when a source cannot be read.

Set GITHUB_TOKEN to raise GitHub's rate limit; the Pages workflow does.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
GENERATED = ROOT / "generated"
TOOL_PAGES = DOCS / "tools"
SCOPE = "@linked.archi/"
RELEASE = re.compile(r"^\d+\.\d+\.\d+$")


def fail(message: str) -> None:
    sys.exit(f"generate.py: {message}")


def fetch(url: str) -> bytes:
    headers = {"User-Agent": "tools.linked.archi site generator"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
            return response.read()
    except (urllib.error.URLError, TimeoutError) as error:
        fail(f"{url}: {error}")
    raise AssertionError("unreachable")


def npm_package(name: str) -> dict:
    full = SCOPE + name
    document = json.loads(fetch("https://registry.npmjs.org/" + urllib.parse.quote(full, safe="@")))
    version = document["dist-tags"]["latest"]
    manifest = document["versions"][version]

    def scoped(field: str) -> dict[str, str]:
        return {key[len(SCOPE):]: value for key, value in (manifest.get(field) or {}).items() if key.startswith(SCOPE)}

    return {
        "version": version,
        "date": document["time"][version][:10],
        "license": manifest.get("license", ""),
        "dependencies": scoped("dependencies"),
        "peers": scoped("peerDependencies"),
        "url": f"https://www.npmjs.com/package/{full}",
    }


def github_release(repo: str, prefix: str) -> dict:
    releases = json.loads(fetch(f"https://api.github.com/repos/{repo}/releases?per_page=100"))
    for release in sorted(releases, key=lambda item: item.get("published_at") or "", reverse=True):
        tag = release["tag_name"]
        version = tag[len(prefix):]
        if not release["draft"] and not release["prerelease"] and tag.startswith(prefix) and RELEASE.match(version):
            return {"version": version, "tag": tag, "date": release["published_at"][:10], "url": release["html_url"],
                    "repo": repo}
    fail(f"{repo} has no release tagged {prefix}<major>.<minor>.<patch>")
    raise AssertionError("unreachable")


def pins_at(repo: str, ref: str, spec: dict) -> dict[str, str]:
    text = fetch(f"https://raw.githubusercontent.com/{repo}/{ref}/{spec['path']}").decode("utf-8")
    pins: dict[str, str] = {}
    if spec.get("format", "package.json") == "package.json":
        manifest = json.loads(text)
        for field in ("dependencies", "devDependencies", "peerDependencies"):
            for name, version in (manifest.get(field) or {}).items():
                if name.startswith(SCOPE):
                    pins[name[len(SCOPE):]] = version
    else:
        for line in text.splitlines():
            name, separator, version = line.partition("=")
            if separator and name.strip() and not name.lstrip().startswith("#"):
                pins[name.strip()] = version.strip()
    return pins


_repositories: dict[str, dict | None] = {}


def public_repository(repo: str) -> dict | None:
    """GitHub's facts on a repository while it is public; None while it is private or does not exist.

    A private repository answers 404 to anyone without access, and `private: true` to anyone with it, so the site
    never links a repository its readers cannot open.
    """
    if repo not in _repositories:
        headers = {"User-Agent": "tools.linked.archi site generator"}
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        url = f"https://api.github.com/repos/{repo}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
                data = json.loads(response.read())
            _repositories[repo] = None if data.get("private", True) else data
        except urllib.error.HTTPError as error:
            if error.code != 404:
                fail(f"{url}: HTTP {error.code}")
            _repositories[repo] = None
        except (urllib.error.URLError, TimeoutError) as error:
            fail(f"{url}: {error}")
    return _repositories[repo]


def resolve(target: str | dict) -> str | None:
    """A link's address: a URL as given, or a GitHub repository (and a path in it) while the repository is public."""
    if isinstance(target, str):
        return target
    repository = public_repository(target["github"])
    if not repository:
        return None
    url = f"https://github.com/{target['github']}"
    return f"{url}/tree/{repository['default_branch']}/{target['path']}" if target.get("path") else url


def check(catalogue: dict, nav: list) -> None:
    tools = {tool["id"] for tool in catalogue["tools"]}
    packages = {package["name"] for package in catalogue["packages"]}
    categories = {category["id"] for category in catalogue["categories"]}
    if len(tools) != len(catalogue["tools"]) or len(packages) != len(catalogue["packages"]):
        fail("a tool id or a package name appears twice in catalogue.yml")
    if len(categories) != len(catalogue["categories"]):
        fail("a category id appears twice in catalogue.yml")
    reading = catalogue["reading"]
    for key, entry in reading.items():
        for field in ("title", "url", "about"):
            if not entry.get(field):
                fail(f"reading {key} has no {field}")
    read = set()
    for kind, items in (("category", catalogue["categories"]), ("tool", catalogue["tools"])):
        for item in items:
            for key in item.get("reading", []):
                if key not in reading:
                    fail(f"{kind} {item['id']}: reading names {key}, which is not under reading in catalogue.yml")
                read.add(key)
    if set(reading) - read:
        fail(f"reading {', '.join(sorted(set(reading) - read))}: no tool and no category names it")
    for tool in catalogue["tools"]:
        if "category" not in tool:
            fail(f"tool {tool['id']} names no category")
        if tool["category"] not in categories:
            fail(f"tool {tool['id']}: its category {tool['category']} is not a category in catalogue.yml")
    sections = nav_sections(nav)
    for category in catalogue["categories"]:
        pages = [f"tools/{tool['id']}.md" for tool in catalogue["tools"] if tool["category"] == category["id"]]
        if not pages:
            fail(f"category {category['id']} has no tool")
        if sections.get(category["name"]) != pages:
            fail(f"mkdocs.yml's nav needs a section {category['name']} that lists these, in this order, and no other: "
                 + ", ".join(pages))
    for tool in catalogue["tools"]:
        for field in ("builds_on", "publishes"):
            for name in tool.get(field, []):
                if name not in packages:
                    fail(f"tool {tool['id']}: {field} names {name}, which is not a package in catalogue.yml")
        for name in tool.get("used_by", []):
            if name not in tools:
                fail(f"tool {tool['id']}: used_by names {name}, which is not a tool in catalogue.yml")
        for link in tool.get("links", []):
            if not link.get("url") and not link.get("github"):
                fail(f"tool {tool['id']}: the link {link.get('label')} has neither a url nor a github repository")
        npm_release = tool.get("release", {}).get("npm")
        if npm_release and npm_release not in packages:
            fail(f"tool {tool['id']}: its release names {npm_release}, which is not a package in catalogue.yml")
    for package in catalogue["packages"]:
        for name in package.get("used_by", []):
            if name not in tools:
                fail(f"package {package['name']}: used_by names {name}, which is not a tool in catalogue.yml")
        if package.get("tool") and package["tool"] not in tools:
            fail(f"package {package['name']}: tool {package['tool']} is not in catalogue.yml")


def nav_sections(nav: list) -> dict[str, list[str]]:
    """The pages each top-level section of the menu lists, in its order."""
    sections: dict[str, list[str]] = {}
    for item in nav:
        if not isinstance(item, dict):
            continue
        for title, value in item.items():
            if isinstance(value, list):
                pages = [next(iter(entry.values())) if isinstance(entry, dict) else entry for entry in value]
                sections[title] = [page for page in pages if isinstance(page, str)]
    return sections


def lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def package_link(name: str, prefix: str) -> str:
    return f"[{name}]({prefix}packages.md#{name})"


def tool_link(tools: dict, tool_id: str, prefix: str) -> str:
    return f"[{tools[tool_id]['name']}]({prefix}tools/{tool_id}.md)"


def pinned(name: str, version: str, latest: dict, note: str = "") -> str:
    text = f"{name} {version}"
    newest = latest.get(name)
    if newest and version != newest:
        text += f" (latest: {newest})"
    return f"{text}, {note}" if note else text


def licence_of(tool: dict, npm: dict) -> str:
    """A tool's licence as npm or GitHub states it: an SPDX identifier, or nothing where neither names one."""
    source = tool.get("release", {})
    if source.get("npm"):
        return npm[source["npm"]]["license"]
    repo = source.get("github") or next((link["github"] for link in tool.get("links", []) if link.get("github")), "")
    repository = public_repository(repo) if repo else None
    spdx = ((repository or {}).get("license") or {}).get("spdx_id") or ""
    return "" if spdx == "NOASSERTION" else spdx


def reading_line(entry: dict, readers: str = "") -> str:
    """A guide or an article: its title, the site it is on and what it covers."""
    site = (urllib.parse.urlsplit(entry["url"]).hostname or "").removeprefix("www.")
    about = entry["about"].strip()
    line = f"- [{entry['title']}]({entry['url']}), on {site}. {about[:1].upper()}{about[1:]}."
    return f"{line} For {readers}." if readers else line


def listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def tool_page(tool: dict, release: dict | None, tools: dict, category: dict, licence: str, reading: dict) -> str:
    lines = [f"# {tool['name']}", "", f"*{tool['kind']}*", "",
             f"{tool.get('subject', tool['name'])} {lower_first(tool['summary'].strip())}", ""]
    if tool.get("about"):
        lines += [tool["about"].strip(), ""]
    facts = []
    if release:
        facts.append(f"**Latest release:** [{release['version']}]({release['url']}), {release['date']}")
    if tool.get("status"):
        facts.append(f"**Status:** {tool['status']}")
    facts.append(f"**Category:** [{category['name']}](../index.md#{category['id']})")
    if licence:
        facts.append(f"**Licence:** {licence}")
    for label, field in (("Builds on", "builds_on"), ("Publishes", "publishes")):
        if tool.get(field):
            facts.append(f"**{label}:** " + ", ".join(package_link(name, "../") for name in tool[field]))
    if tool.get("used_by"):
        facts.append("**Used by:** " + ", ".join(f"[{tools[t]['name']}]({t}.md)" for t in tool["used_by"]))
    if facts:
        lines += [f"- {fact}" for fact in facts] + [""]
    if tool.get("get"):
        text = tool["get"].strip()
        if release:
            text = text.replace("{version}", release["version"]).replace("{release_url}", release["url"])
        lines += ["## Get it", "", text, ""]
    links = [(link["label"], resolve(link.get("url") or link)) for link in tool.get("links", [])]
    links = [(label, url) for label, url in links if url]
    if links:
        lines += ["## Links", ""] + [f"- [{label}]({url})" for label, url in links] + [""]
    keys = list(dict.fromkeys(tool.get("reading", []) + category.get("reading", [])))
    if keys:
        lines += ["## Guides and articles", ""] + [reading_line(reading[key]) for key in keys] + [""]
    return "\n".join(lines)


def main() -> None:
    catalogue = yaml.safe_load((ROOT / "catalogue.yml").read_text(encoding="utf-8"))
    config = yaml.safe_load((ROOT / "mkdocs.yml").read_text(encoding="utf-8"))
    check(catalogue, config.get("nav", []))
    tools = {tool["id"]: tool for tool in catalogue["tools"]}
    categories = {category["id"]: category for category in catalogue["categories"]}
    reading = catalogue["reading"]

    npm = {package["name"]: npm_package(package["name"]) for package in catalogue["packages"]}
    latest = {name: data["version"] for name, data in npm.items()}
    releases: dict[str, dict] = {}
    pins: dict[str, list[tuple[str, str, str]]] = {}
    for tool in catalogue["tools"]:
        source = tool.get("release")
        if not source:
            continue
        if "github" in source:
            releases[tool["id"]] = github_release(source["github"], source["tag"])
        else:
            data = npm[source["npm"]]
            releases[tool["id"]] = {"version": data["version"], "date": data["date"], "url": data["url"]}
        release = releases[tool["id"]]
        for spec in tool.get("pins", []):
            repo = spec.get("repo") or release.get("repo")
            ref = spec.get("ref", release.get("tag", "")).replace("{version}", release["version"])
            if not repo or not ref:
                fail(f"tool {tool['id']}: a pin needs a repository and a tag")
            for name, version in pins_at(repo, ref, spec).items():
                pins.setdefault(tool["id"], []).append((name, version, spec.get("note", "")))
    today = dt.date.today().isoformat()
    as_of = f"*Versions as published on npm and GitHub, read on {today}.*"

    # Tools: a page each, and on the home page a table for each category.
    pages = {tool["id"]: tool_page(tool, releases.get(tool["id"]), tools, categories[tool["category"]],
                                   licence_of(tool, npm), reading)
             for tool in catalogue["tools"]}
    rows = []
    for category in catalogue["categories"]:
        rows += [f"### {category['name']} {{#{category['id']}}}", "", category["about"].strip(), "",
                 "| Tool | What it does | Latest release |", "| --- | --- | --- |"]
        for tool in catalogue["tools"]:
            if tool["category"] != category["id"]:
                continue
            release = releases.get(tool["id"])
            state = (f"[{release['version']}]({release['url']})<br>{release['date']}" if release
                     else tool.get("status", "—"))
            rows.append(f"| {tool_link(tools, tool['id'], '')} | {tool['summary'].strip()} | {state} |")
        rows.append("")
    tools_list = "\n".join(rows + [as_of, ""])

    # Guides and articles: by category, each with the tools it concerns.
    rows = []
    for category in catalogue["categories"]:
        readers: dict[str, list[str]] = {}
        for tool in catalogue["tools"]:
            if tool["category"] == category["id"]:
                for key in tool.get("reading", []):
                    readers.setdefault(key, []).append(tool_link(tools, tool["id"], ""))
        for key in category.get("reading", []):
            readers.setdefault(key, [])
        rows += [f"## {category['name']} {{#{category['id']}}}", ""]
        rows += [reading_line(reading[key], listed(names) if names else "") for key, names in readers.items()]
        rows.append("")
    reading_list = "\n".join(rows)

    # Packages: a table, then a section each.
    rows = ["| Package | What it is | Latest | Used by |", "| --- | --- | --- | --- |"]
    sections = []
    for package in catalogue["packages"]:
        name, data = package["name"], npm[package["name"]]
        users = ", ".join(tools[t]["name"] for t in package.get("used_by", [])) or "—"
        rows.append(f"| [{name}](#{name}) | {package['summary'].strip()} | {data['version']} | {users} |")
        summary = package["summary"].strip()
        if package.get("tool"):
            summary += f" See {tool_link(tools, package['tool'], '')}."
        facts = [f"**Latest:** [{data['version']}]({data['url']}), published {data['date']}, {data['license']}",
                 f"**Install:** `npm install {SCOPE}{name}@{data['version']}`"]
        uses = [pinned(dep, version, latest) for dep, version in data["dependencies"].items()]
        uses += [pinned(dep, version, latest, "as its peer") for dep, version in data["peers"].items()]
        if uses:
            facts.append("**Uses:** " + "; ".join(uses))
        used_by = [tool_link(tools, t, "") for t in package.get("used_by", [])]
        if used_by or package.get("note"):
            facts.append("**Used by:** " + ", ".join(used_by) + (". " if used_by and package.get("note") else "")
                         + (package.get("note") or ""))
        if package.get("planned"):
            facts.append(f"**Planned use:** {package['planned']}")
        facts.append(f"**Released:** {package['released']}")
        source = resolve(package["source"]) if package.get("source") else None
        if source:
            facts.append(f"**Source:** [{source.removeprefix('https://')}]({source})")
        sections += [f"## {SCOPE}{name} {{#{name}}}", "", summary, ""] + [f"- {fact}" for fact in facts] + [""]
    packages_list = "\n".join(rows + ["", as_of, ""] + sections)

    # Compatibility: what each release uses.
    rows = ["| Release | Linked.Archi packages it uses |", "| --- | --- |"]
    for tool in catalogue["tools"]:
        if tool["id"] in pins:
            used = "; ".join(pinned(name, version, latest, note) for name, version, note in pins[tool["id"]])
            rows.append(f"| {tool_link(tools, tool['id'], '')} {releases[tool['id']]['version']} | {used} |")
    for package in catalogue["packages"]:
        data = npm[package["name"]]
        used = [pinned(dep, version, latest) for dep, version in data["dependencies"].items()]
        used += [pinned(dep, version, latest, "as its peer") for dep, version in data["peers"].items()]
        if used:  # A package that names no other Linked.Archi package has nothing to line up.
            rows.append(f"| [{package['name']}](packages.md#{package['name']}) {data['version']} | {'; '.join(used)} |")
    compatibility_list = "\n".join(rows + ["", as_of, ""])

    for folder in (GENERATED, TOOL_PAGES):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    for tool_id, text in pages.items():
        (TOOL_PAGES / f"{tool_id}.md").write_text(text, encoding="utf-8")
    (GENERATED / "tools-list.md").write_text(tools_list, encoding="utf-8")
    (GENERATED / "packages-list.md").write_text(packages_list, encoding="utf-8")
    (GENERATED / "compatibility-list.md").write_text(compatibility_list, encoding="utf-8")
    (GENERATED / "reading-list.md").write_text(reading_list, encoding="utf-8")
    print(f"generate.py: {len(pages)} tool pages in {len(categories)} categories, {len(npm)} packages, "
          f"{len(releases)} releases, {len(reading)} guides and articles ({today})")


if __name__ == "__main__":
    main()
