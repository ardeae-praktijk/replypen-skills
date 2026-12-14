# The project wrapper: what it holds, how to keep it clean

**North star.** The wrapper (`.agents/skills/replypen`, plus any `replypen-*` siblings) is the project's
DNA on top of this core: names, homes, policy, routing. Anything another project could use unchanged
lives in this core or the public kit ([replypen-brain-skills](https://github.com/replypen/replypen-brain-skills))
and is linked, never copied.

## Brain or wrapper: which tool serves whom

| Tool | Serves | Home of its knowledge |
|---|---|---|
| **ReplyPen run** (the brain) | Customers self-serving: in-app chat, and mail or phone only where that is the product we sell (a practice's or tenant's own mailbox) | The product's brain |
| **Coding agent** (Claude Code, T3) with the wrapper | Our staff: our own support inbox (mailbox review, chat handovers), harder cases, ops, development | The wrapper; links into the brain for what customers are told, never copies it |

- Our own support mail is a coding-agent job, never a ReplyPen run: a staff rule belongs in the wrapper,
  not in a staff brain or a staff-only brain file. Our own support inboxes have no ReplyPen watch
  (`rp project mailbox ls` → `mode: off`); one found `live` or `shadow` is a leftover: switch it off
  (`rp project mailbox mode <id> off`). A staff-originated ReplyPen mail (`origin: originate`) is fine.
  Not every own mailbox is a support inbox: a personal one kept live as a deliberate ReplyPen trial stays
  on. The operator's private mailbox list names each one; read it before switching anything off.
- **The brain is a virtual employee**, not a FAQ. It keeps everything that helps it work out with the
  customer what is going on, and it knows what staff can do that it cannot: "I can't fix a login lockout
  here, but our staff have a recipe; I'll hand it over with your account email and what you see". Keep
  per case: the symptoms, the likely causes, what the customer can do, what only staff can do (one line),
  and what to gather for the handover.
- **The wrapper keeps the staff execution**: how staff carry out what the brain only names (write sets,
  SQL, actions a human approves, code pointers) and internal judgement the customer must not read as a
  promise (refund or goodwill policy, which mistakes are ours). The brain names the step; the wrapper
  holds the recipe and links the brain case.
- Before moving text out of a brain, show the owner the concrete paragraphs (keep / to wrapper / keep a
  one-line hint) and move only what they confirm.
- Exception: a script that needs production credentials lives in the brain (it runs on the box via
  `rp dev console bash run`); its doc says it is operator-only and carries `surfaces: [console]`.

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
   A customer-facing case rule (symptom, cause, what to tell the customer) that the brain lacks moves
   into the brain case in the same pass ([brain-publish](https://github.com/replypen/replypen-brain-skills/blob/main/skills/brain-publish/SKILL.md),
   a tenant fact to its profile key); the leaf keeps the code pointer and links the case. Never park
   it as a later to-do list.
4. No who/when stamps; keep the reason. A date stays only when it is operative (a deadline, a cutover).
5. Cold read: a fresh agent with only a task sentence and the repo must reach the right file and
   command within the entry plus two leaves, and the command must run.
