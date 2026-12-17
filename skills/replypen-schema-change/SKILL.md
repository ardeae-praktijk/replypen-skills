---
name: replypen-schema-change
description: >-
  Change your product's database schema without silently breaking ReplyPen on top of it. Use before
  a migration that drops, renames or retypes a column or table, changes a grant or a search/format
  convention, or adds a sensitive column, in a repo whose production database a ReplyPen project reads;
  also when ReplyPen stops drafting right after a deploy. Read the project's `replypen` wrapper first:
  it names the projects, DSNs, brain repos and hot tables.
---

# replypen-schema-change

Edit in [replypen/replypen-skills](https://github.com/replypen/replypen-skills) only: installed copies are overwritten on update.

## Why this bites

ReplyPen reads your production database live. Most access is derived per run from live columns,
so an added or dropped column is usually fine. Anything that **names** a column is pinned:

- project config stored in ReplyPen itself (the PII directory mapping, database controls, principal
  SQL): invisible to a grep of any repo;
- brain code (Python tools, SQL, probes) in the brain repos;
- per-run views: they depend on the column, so a plain `DROP COLUMN` fails while a run is open.

A dropped column still named in the PII directory stops every draft for that project until the
config is fixed. A wildcard rule also shows a newly added column to the agent by default.

## Before the migration

1. For each project in your wrapper:
   `rp --project <project> project database check --drop <table>.<column>` (`--rename <table>.<old>=<new>`
   for a rename; repeatable; optional DSN env name first; `--help` is truth). Needs a project-wide login
   (`config:read`). Exit 0 = nothing names it, 1 = references, 5 = could not check (retry, don't migrate).
2. Exit 1 → each `exact`/`likely` line names a setting key or brain `file:line`. Change the consumer first
   (ask the ReplyPen operator for a config key, a PR on the brain repo), re-run until clean, then migrate.
   `uncertain` lines are not counted: read them (often a historical regex or comment).
3. Grep the brain repos your wrapper lists that you can read (`rg -nw <column>`); treat dynamic SQL as a
   hit to check, not a pass.
4. Expand/contract: stop using the column in code → deploy → check → drop. A rename = add the new
   column, switch consumers, drop the old one. Never `CASCADE` over views you don't own unless step 1
   is clean: the cascade removes the view, not the config that names the column.
5. New column holding personal or secret data → ask the operator to hide it before it ships.

## After the deploy

- `rp --project <project> fleet health` (non-zero = unhealthy; config naming a missing column shows here).
- Your wrapper's smoke check, if it has one (a fresh simulated run on a reference tenant; a replay of an
  old run reuses its stored lookups and can pass while live runs fail).

## When it already broke

Symptoms: drafts stop for every tenant at once, threads land in status `error` with
`column "…" does not exist`, a schema-drift alert. Fix the config (step 2), then the inbox **Process now**
(or the Gmail add-on's Write reply) on the threads that failed; new mail in them is picked up again on
its own.

## What the wrapper adds

Projects and DSNs to check, the brain repos you can read, hot tables, the smoke command, who to ask
for a config change. Template: [replypen-core wrapper](../replypen-core/references/wrapper.md).
