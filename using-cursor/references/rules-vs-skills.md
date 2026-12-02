# Cursor Rules vs Skills

Learn: https://cursor.com/learn/customizing-agents · Skills help: https://cursor.com/help/customization/skills

## Decision
| | Rules | Skills |
|--|-------|--------|
| When loaded | Every (or matching) conversation | Only when relevant or `/` invoked |
| Purpose | Always-on conventions / constraints | Multi-step workflows |
| Context cost | Always pays | Full body only when used |
| Best for | What Agent should always know | What Agent can do when asked |

**Default:** short rule. Repeated multi-step process -> skill. Do not put long procedures in rules.

## Rules hygiene
- Complement linters; do not restate what tooling already enforces.
- Do not dump every CLI; Agent knows common tools. Add project-specific commands only.
- Start small; add a rule only when Agent repeats the same mistake.
- Account **User Rules** live in Settings/Customize -> Rules (synced). Local `~/.cursor/rules/*.mdc` / paste `.txt` are **not** the live account SSOT for bots -- see [using-cursor/references/user-rules-mirror.md](user-rules-mirror.md).

## Account User Rules (bots)
Agents cannot read live cloud User Rules without a human paste. Ops: paste/dump + hash mirror; never trust aicontext / `state.vscdb` / `~/.cursor/rules` as live SSOT. Full lock: [using-cursor/references/user-rules-mirror.md](user-rules-mirror.md). Prefer project `.cursor/rules` when agents must read without paste.

## Skills hygiene
- Description must state **when** to use; that is the discovery signal.
- Prefer `paths` for file-scoped guidance instead of always-on rules.
- Use `disable-model-invocation: true` when the workflow must stay slash-only.

## Migrate
- Dynamic "apply intelligently" rules and slash commands -> `/migrate-to-skills`.
- Keep `alwaysApply: true` / globs rules as rules.
- After migrate, delete the old rule/command only if the skill is verified.

## Pairing
- Skill file mechanics -> [using-cursor/references/skills-howto.md](skills-howto.md)
- Account Rules mirror -> [using-cursor/references/user-rules-mirror.md](user-rules-mirror.md)
- Set map -> [using-cursor](../../using-cursor/SKILL.md)

