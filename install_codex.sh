#!/usr/bin/env bash
set -e errexit

echo "Adding marketplace on Codex"
codex plugin marketplace add ./

# Codex plugins carry only skills: install the agents as custom agents in ~/.codex/agents/
echo "Installing agents on Codex"
python3 scripts/setup-agents.py --target codex

echo "Open Codex, run /plugins and install the plugins from 'software-engineering-skills' (programming-skills first)"
