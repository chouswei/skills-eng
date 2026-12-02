# Cursor Skills how-to

Docs: https://cursor.com/docs/skills · Help: https://cursor.com/help/customization/skills

## What
A skill is a folder with `SKILL.md` (YAML frontmatter + Markdown steps). Optional: `scripts/`, `references/`, `assets/`. Keep `SKILL.md` short; load detail on demand.

## Where Cursor loads skills
| Location | Scope |
|----------|--------|
| `.cursor/skills/` or `.agents/skills/` | Project (commit for the team / Cloud Agents checkout) |
| `~/.cursor/skills/` or `~/.agents/skills/` | User-global on this machine |
| Nested `apps/web/.cursor/skills/` | Auto-scoped to that subtree |
| `.claude/skills/`, `.codex/skills/` (+ home dirs) | Compatibility |

Identity = folder that contains `SKILL.md`, not a parent category folder. Nested categories are OK for grouping.

## Frontmatter (required)
- `name` -- lowercase, numbers, hyphens; **must match** parent folder name
- `description` -- what + when; Agent matches tasks against this

Optional: `paths` (globs; only surface when matching files), `disable-model-invocation: true` (slash-only), `icon` / `color` (Custom Mode badge), `metadata`

Legacy `globs` still accepted; new skills use `paths`.

## How Agent uses them
1. On start, Cursor discovers skills and shows name/description (~cheap).
2. Agent loads full `SKILL.md` when the task matches (unless disabled).
3. Manual: type `/skill-name` or `@` attach. One message attach; for whole session use as Custom Mode (Option/Alt+Enter).
4. View: Customize sidebar -> Skills.

## Create
1. Prefer `/create-skill` in Agent chat and describe the workflow.
2. Or hand-write `.cursor/skills/<name>/SKILL.md`.
3. Migrate eligible rules/commands with `/migrate-to-skills` (Cursor 2.4+). Does **not** migrate `alwaysApply: true`, globs rules, or account User Rules.

## Progressive disclosure
Put long checklists in `references/`; scripts in `scripts/`; templates in `assets/`. Point to them from `SKILL.md` with relative paths.

## Pairing
- Rules vs skills decision -> [using-cursor/references/rules-vs-skills.md](rules-vs-skills.md)
- Cloud / sync -> [using-cursor/references/cloud-agents.md](cloud-agents.md)
- Set map -> [using-cursor](../../using-cursor/SKILL.md)

