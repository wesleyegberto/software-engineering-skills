---
description: Review a README or guide for a new reader. Checks that it is clear and friendly, and proposes what to simplify, cut or move to auxiliary docs.
argument-hint: "<path to the document> [audience]"
---

Review the document in `$ARGUMENTS` (a path; an optional audience after it, default: a developer who just installed the project and has never seen it). Report; do not edit the document unless the user asks.

## 1. Read it twice

1. Load the `docs:technical-writing` skill and read the document as its owner would: mode (tutorial, how-to, reference or explanation), sentence rules, slop pass.
2. Get a second opinion that your own reading cannot give you. Spawn one read-only agent in a clean context (`Agent`) that reads **only the document** (plus a check that each relative link target exists) and answers as the audience. Give it the audience, the document path and these questions, and nothing about your own findings:
   - What is this, and what would you do first for the most common task? Where did you have to guess?
   - The five most confusing or intimidating places (quote the line, say why), including undefined jargon.
   - What is too long or too detailed for this document, and what the reader needs instead.
   - What is repeated or contradictory.
   - Broken or unclear links and anchors.

## 2. Check these points yourself

- **First screen:** within the first screen, does the reader know what it is, who it is for and what to do first? Is there a quick start before any reference?
- **One mode per section:** where does reference (tables of files, ids, scripts) or explanation (internals, history) interrupt the path of someone who only wants to use it?
- **Jargon:** every term of the project (unit, tier, gate, lens, worktree, internal library names) is either defined on first use or replaced by the word a user would say.
- **Repetition:** the same fact in more than one section. Keep one, link the others.
- **Length and depth:** sections over about 30 lines, tables with more than about 6 columns or rows of internals, scripts and file names that only a maintainer needs. Candidates for an auxiliary page.
- **Truth:** every command, path, flag, file name and count in the document exists at this commit. Run or grep at least the commands and the paths a new user would copy.
- **Navigation:** headings carry the point, anchors work, each moved detail has a link where it used to be.

## 3. Report

Findings first, most harmful first, each with the line or heading, why it hurts a new reader and the fix: **cut**, **simplify**, **move to** `<auxiliary page>` or **keep**. Then a proposed outline (headings only, at most 12) for a version the audience can follow in five minutes, and what goes to auxiliary docs. Say which findings come from the agent that read it cold and which from your own pass. End by asking which of the changes to apply.
