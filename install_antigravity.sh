#!/usr/bin/env bash
set -e errexit

# Antigravity reads the agents from the plugin, but rejects Claude Code tool names and models:
# stage copies with the agents' frontmatter reduced to name and description, then install those.
echo "Staging plugins for Antigravity"
python3 scripts/setup-agents.py --target antigravity

echo "Installing extensions on Antigravity"
for plugin in programming-skills java python node frontend devops docs architecture workflow; do
  agy plugin install "./build/antigravity/$plugin/"
done
