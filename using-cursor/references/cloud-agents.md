# Cursor Cloud Agents

Help: https://cursor.com/help/ai-features/cloud-agents · Skills sync: https://cursor.com/docs/skills

## Start a Cloud Agent
- IDE: choose **Cloud** under the agent input
- Web: cursor.com/agents
- Slack / GitHub / Bitbucket / Linear: @Cursor (where enabled)
- API: Cloud Agent API

## Skills availability
| Source | Cloud Agent |
|--------|-------------|
| Project `.cursor/skills/` or `.agents/skills/` in the repo | Available (checkout) |
| Personal `~/.cursor/skills/` on laptop | **Not** automatic unless synced |
| `~/.agents/skills/` | Stays local; not synced |
| Team marketplace / Required plugin | Install for team + Cloud |

### Sync personal skills
1. Settings -> Agents
2. Context and Tools -> **Sync Skills for Cloud Agents**
3. Confirm (copies `~/.cursor/skills/` for your Cloud Agents; private to you)

Or start sync from Customize -> Skills. Team admins may disable sync under Team Settings -> Security & Identity.

### Alternatives without sync
- Commit skills into the repo
- Install into the Cloud VM via `.cursor/environment.json` install script into `~/.cursor/skills/` on the VM
- Team marketplace publish
- Agents API `skills` array at create time

## Hooks / local config
User-level hooks from `~/.cursor/hooks.json` and some IDE-only hooks do not apply on Cursor-managed Cloud Agents. Prefer project hooks / repo config when Cloud must see them.

## Pairing
- Local skill layout -> [using-cursor/references/skills-howto.md](skills-howto.md)
- Set map -> [using-cursor](../../using-cursor/SKILL.md)

