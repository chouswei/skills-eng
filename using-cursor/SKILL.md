---
name: using-cursor
description: >-
  Use when the task is about how to use Cursor itself -- Agent Skills, Rules vs
  Skills, account User Rules mirror for bots, Cloud Agents, slash builtins, or
  where skills live.
metadata:
  pattern: pipeline
  version: '1.0.2'
---
# Using Cursor (skill set map)

One skill; open the matching reference file below. Docs SSOT: https://cursor.com/docs/skills and https://cursor.com/help/customization/skills. Learn: https://cursor.com/learn/customizing-agents.

## References in this skill
| Skill | Use when |
|-------|----------|
| `references/skills-howto.md` | Create, place, invoke, scope, or migrate Agent Skills |
| `references/rules-vs-skills.md` | Choose rules vs skills; avoid stuffing always-on context |
| `references/user-rules-mirror.md` | Account User Rules for bots: paste/dump + hash; never trust machine cache |
| `references/cloud-agents.md` | Cloud Agents, personal skill sync, project skills on remote |

## Built-in Cursor slash skills (partial)
Type `/` in Agent chat. High-value ones:
- `/create-skill` -- scaffold a skill
- `/migrate-to-skills` -- convert eligible rules/commands to skills
- `/create-rule` -- author Rules
- `/review` -- pick a code-review agent
- `/create-hook`, `/automate`, `/autopilot`, `/shell`, `/split-to-prs`

## Defaults for this user (house)
- User Rules SSOT: account Settings -> Rules (synced). For bots: paste/dump + hash only -- `references/user-rules-mirror.md`. Local `~/.cursor/rules/*.mdc` and paste `.txt` are staging/backup only.
- Pack skills come from the split skill repos, linked into `~/.cursor/skills/` by the team installer script. workflow skills (sand-workflow) are separate from pack skills unless copied into Cursor dirs.
- Model for a spawned agent, including cloud agents: it comes from the team role map, the owner's User Rules in account Settings -> Rules, or the owner's words in that turn; this skill sets no model.

## Pairing
- Authoring LLM-consumed skill prose -> pack `skill-creator` / `prompt-writing-discipline`
- Publishing via skill.fish -> pack `skillfish`
- SSOT code lock reviews -> ssot-lock-gap-review (the `ssot-lock-gap-review` skill, if installed)

## History
- 1.0.2 (2026-12-10): pack skills now come from the split skill repos, not the retired pack.
