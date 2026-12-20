#!/usr/bin/env python3
"""Generate Cursor, Codex and Antigravity manifests from each plugin's .claude-plugin/plugin.json.

Outputs:
  plugins/<name>/plugin.json                 (Antigravity; only name, description and version are set)
  plugins/<name>/.cursor-plugin/plugin.json
  plugins/<name>/.codex-plugin/plugin.json   (skills only; Codex has no agents/commands)
  .cursor-plugin/marketplace.json
  .agents/plugins/marketplace.json           (Codex marketplace)
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGINS = ROOT / "plugins"
REPO = "https://github.com/wesleyegberto/software-engineering-skills"
MARKETPLACE = "software-engineering-skills"
OWNER = {"name": "Wesley Egberto"}


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def main() -> None:
    cursor_entries, codex_entries = [], []
    for pdir in sorted(p for p in PLUGINS.iterdir() if (p / ".claude-plugin/plugin.json").exists()):
        src = json.loads((pdir / ".claude-plugin/plugin.json").read_text())
        name, desc = src["name"], src["description"]
        version = src.get("version", "1.0.0")
        tags = src.get("tags", [])
        author = src.get("author", OWNER)

        write(pdir / "plugin.json", {
            "$schema": "https://antigravity.google/schemas/v1/plugin.json",
            "name": name,
            "description": desc,
            "version": version,
        })

        write(pdir / ".cursor-plugin/plugin.json", {
            "name": name,
            "displayName": name,
            "version": version,
            "description": desc,
            "author": author,
            "homepage": REPO,
            "repository": REPO,
            "license": src.get("license", "MIT"),
            "keywords": tags,
        })

        write(pdir / ".codex-plugin/plugin.json", {
            "name": name,
            "version": version,
            "description": desc,
            "author": {**author, "url": REPO},
            "homepage": REPO,
            "repository": REPO,
            "license": src.get("license", "MIT"),
            "keywords": tags,
            "skills": "./skills/",
            "interface": {
                "displayName": name,
                "shortDescription": desc,
                "developerName": author["name"],
                "category": src.get("category", "Coding"),
                "websiteURL": REPO,
            },
        })

        cursor_entries.append({"name": name, "source": name, "description": desc})
        codex_entries.append({
            "name": name,
            "source": {"source": "local", "path": f"./plugins/{name}"},
            "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
            "category": src.get("category", "Coding"),
        })

    write(ROOT / ".cursor-plugin/marketplace.json", {
        "name": MARKETPLACE,
        "owner": OWNER,
        "metadata": {"description": "Agents, commands and skills for software engineering", "pluginRoot": "plugins"},
        "plugins": cursor_entries,
    })
    write(ROOT / ".agents/plugins/marketplace.json", {
        "name": MARKETPLACE,
        "interface": {"displayName": "Software Engineering Skills"},
        "plugins": codex_entries,
    })
    print(f"Generated manifests for {len(cursor_entries)} plugins")


if __name__ == "__main__":
    main()
