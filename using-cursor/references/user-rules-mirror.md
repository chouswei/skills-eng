# Cursor User Rules mirror

Docs: https://cursor.com/help/customization/rules

## Lock (binding)
**Account User Rules** (Customize / Settings → Rules, cloud-synced to the Cursor account) are **not** agent-readable via CLI, public API, profile export, deep link dump, or machine cache.

Live account Rules for bots/agents = **user paste or dump only**, then:

1. Store the paste as a dated mirror (e.g. staging `.txt` or ops note).
2. **Hash** the mirror (content hash). Treat that hash as the mirror id.
3. On later reads, use the mirror **only if** the hash still matches the last user-confirmed paste.
4. If the user edits Rules in the UI, require a **fresh paste** before updating the mirror.

## Never trust as live account SSOT
- `aicontext` / `personalContext` blobs on a machine
- `state.vscdb` (pre-cloud local DB; stale after ~0.50)
- `~/.cursor/rules` or `%USERPROFILE%\\.cursor\\rules` (machine-local; docs: does **not** sync with account User Rules)
- Profile exports (User Rules and Team Rules are omitted)

## When agents must read without paste
Use **project** rules the checkout can see:
- `.cursor/rules/**` (version-controlled)
- `AGENTS.md` / `CLAUDE.md` at project root when the product loads them

Do **not** pretend those are account User Rules. They are a different tier (precedence when conflicts: Team > Project > User).

## Product facts (why paste)
- Account User Rules sync on **sign-in** into the product UI for that account.
- No documented agent path to pull the full account set into a file.
- Rule deeplinks share/add one rule with user confirm — not a bulk export for agents.

## Pairing
- Rules vs skills decision -> [using-cursor/references/rules-vs-skills.md](rules-vs-skills.md)
- Set map -> [using-cursor](../../using-cursor/SKILL.md)

