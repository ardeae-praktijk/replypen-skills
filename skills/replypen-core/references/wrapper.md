# The project wrapper: what it holds, how to keep it clean

**North star.** The wrapper (`.agents/skills/replypen`, plus any `replypen-*` siblings) is the project's
DNA on top of this core: names, homes, policy, routing. Anything another project could use unchanged
lives in this core or the public kit ([replypen-brain-skills](https://github.com/replypen/replypen-brain-skills))
and is linked, never copied.

## Wrapper or brain: who executes it

| Knowledge used by | Home |
|---|---|
| A ReplyPen run: customer chat, inbox drafts a human reviews, phone | The product's brain. Staff-only parts carry `surfaces:` so customer surfaces (`chat`) never see them |
| Only a coding-agent session (staff investigation, ops, development) | The wrapper. No separate staff brain for staff-only knowledge |
| A script that needs production credentials | The brain (it runs on the box via `rp dev console bash run`), even when only staff call it; the wrapper links it |

The audience doesn't decide the home; the executor does: an inbox draft is staff-reviewed but runs in
ReplyPen, so its rules live in the brain.

## Entry (`SKILL.md`, ≤ 80 lines)

- The project(s), tenants and brains, with who owns each brain.
- Where each finding class lands (product fix, brain gap, setting, expected behaviour): list ids, repos.
- A task router to leaves and sibling skills: one row per intent.
- The local hard rules: which writes, which customer contact, which private data, with their approval path.

## Leaves (≤ 150 lines each)

- One concern per file. Intent first, then the source files and script names to open.
- `rp <cmd> --help` and `rp dev console bash list` are command truth. An example earns its place only
  when its shape is not guessable; a flag needed on every call (an unbound checkout's `--project`) is
  stated once in the entry.
- Product workflows (a mail review, an onboarding) are leaves or sibling skills, never the entry.
- Cases the brain already handles live in the brain; the leaf keeps what only a developer needs (write
  sets, source files, action boundaries, staging traps) and points to the brain case for the rest.

## Always local

Private facts (tenants, people, list ids, DSN names), tenant-isolation rules, access and write policy,
and product workflows. These never move to the core or the kit.

## Links

- Public kit and this core: by GitHub URL, so the link works without a sibling checkout.
- A private sibling repo: by path in backticks (`../<repo>/docs/x.md`).
- Inside the wrapper: relative Markdown links; `§ Heading` references name a heading that exists.

## The pass (monthly, or after a big change)

One pass per consumer repo: its wrapper and the brain(s) that wrapper names. Ask for it as "the wrapper
hygiene pass on <repo>".

1. Run the check from the consumer repo; fix every ERROR:
   `python3 .agents/skills/replypen-core/scripts/wrapper_check.py` (all sibling `replypen*` skills;
   or name dirs). ERROR: a dead relative link or anchor, a share token, an `rp` command the installed
   `rp` does not know. WARN: budgets, who/when stamps, a command line repeated ≥ 3 times, a paragraph
   copied from this core.
2. Judge each paragraph:
   - Does it change an agent's decision? No → cut.
   - Would a capable model do this unprompted? Yes → cut.
   - Is it one case dressed as a rule? State the principle, keep one example.
   - Is it owned elsewhere (core, kit, brain case, `--help`)? Link it.
3. **Move, never drop.** Before editing, list every normative sentence (never, always, must, only,
   "not a finding"); after, each maps to a line in the new tree or to the owner it now links. A cut
   rule names its new home.
   A case rule a run needs (symptom, cause, what to tell the customer) that the brain lacks moves
   into the brain case in the same pass ([brain-publish](https://github.com/replypen/replypen-brain-skills/blob/main/skills/brain-publish/SKILL.md),
   a tenant fact to its profile key); the leaf keeps the code pointer and links the case. Never park
   it as a later to-do list.
4. No who/when stamps; keep the reason. A date stays only when it is operative (a deadline, a cutover).
5. Cold read: a fresh agent with only a task sentence and the repo must reach the right file and
   command within the entry plus two leaves, and the command must run.
