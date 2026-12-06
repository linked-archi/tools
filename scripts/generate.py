#!/usr/bin/env python3
"""Writes tools.linked.archi's generated pages from catalogue.yml and from what npm and GitHub publish.

Run it before `mkdocs build`: the tool pages (docs/tools/) and the tables in generated/ are its output, and
neither is kept in Git. It reads each package's latest version on npm and each tool's latest release on GitHub,
then the manifests at that release's tag, so the versions on the site are the published ones. It stops with an
error, and writes nothing, when the catalogue refers to something it does not hold or a source cannot be read.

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


def check(catalogue: dict, nav_pages: set[str]) -> None:
    tools = {tool["id"] for tool in catalogue["tools"]}
    packages = {package["name"] for package in catalogue["packages"]}
    if len(tools) != len(catalogue["tools"]) or len(packages) != len(catalogue["packages"]):
        fail("a tool id or a package name appears twice in catalogue.yml")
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
        if f"tools/{tool['id']}.md" not in nav_pages:
            fail(f"tool {tool['id']} has no tools/{tool['id']}.md entry in mkdocs.yml's nav")
        npm_release = tool.get("release", {}).get("npm")
        if npm_release and npm_release not in packages:
            fail(f"tool {tool['id']}: its release names {npm_release}, which is not a package in catalogue.yml")
    for package in catalogue["packages"]:
        for name in package.get("used_by", []):
            if name not in tools:
                fail(f"package {package['name']}: used_by names {name}, which is not a tool in catalogue.yml")
        if package.get("tool") and package["tool"] not in tools:
            fail(f"package {package['name']}: tool {package['tool']} is not in catalogue.yml")


def nav_entries(nav: list) -> set[str]:
    pages: set[str] = set()
    for item in nav:
        values = item.values() if isinstance(item, dict) else [item]
        for value in values:
            if isinstance(value, list):
                pages |= nav_entries(value)
            elif isinstance(value, str):
                pages.add(value)
    return pages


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


def tool_page(tool: dict, release: dict | None, tools: dict) -> str:
    lines = [f"# {tool['name']}", "", f"*{tool['kind']}*", "",
             f"{tool.get('subject', tool['name'])} {lower_first(tool['summary'].strip())}", ""]
    if tool.get("about"):
        lines += [tool["about"].strip(), ""]
    facts = []
    if release:
        facts.append(f"**Latest release:** [{release['version']}]({release['url']}), {release['date']}")
    if tool.get("status"):
        facts.append(f"**Status:** {tool['status']}")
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
    return "\n".join(lines)


def main() -> None:
    catalogue = yaml.safe_load((ROOT / "catalogue.yml").read_text(encoding="utf-8"))
    config = yaml.safe_load((ROOT / "mkdocs.yml").read_text(encoding="utf-8"))
    check(catalogue, nav_entries(config.get("nav", [])))
    tools = {tool["id"]: tool for tool in catalogue["tools"]}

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

    # Tools: a page each, and the table on the home page.
    pages = {tool["id"]: tool_page(tool, releases.get(tool["id"]), tools) for tool in catalogue["tools"]}
    rows = ["| Tool | What it does | Latest release |", "| --- | --- | --- |"]
    for tool in catalogue["tools"]:
        release = releases.get(tool["id"])
        state = f"[{release['version']}]({release['url']})<br>{release['date']}" if release else tool.get("status", "—")
        rows.append(f"| {tool_link(tools, tool['id'], '')} | {tool['summary'].strip()} | {state} |")
    tools_list = "\n".join(rows + ["", as_of, ""])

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
    print(f"generate.py: {len(pages)} tool pages, {len(npm)} packages, {len(releases)} releases ({today})")


if __name__ == "__main__":
    main()
