#!/usr/bin/env bash
set -e errexit

echo "Adding marketplace on Codex"
codex plugin marketplace add ./

echo "Open Codex, run /plugins and install the plugins from 'software-engineering-skills' (programming-skills first)"
