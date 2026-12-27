---
name: skillsearch-dev
description: Use when the user calls skillsearch-dev or explicitly requests a library or previous skill search focused on implementation, integrations, testing and debugging. Select matching resources and carry out the project task.
---

# skillsearch-dev

Keep the user's request and active project. Start the search with `--category dev`.

Trace the existing code path and reproduce the problem when applicable. Match framework versions and repository patterns. Implement the smallest working change and run focused regression checks.

Read [the shared skillsearch instructions](../skillsearch/SKILL.md) relative to this shortcut's folder and follow the full workflow directly. Use `../skillsearch/scripts/skillsearch.py` from the same installation. If needed, locate the companion directory at `~/.agents/skills/skillsearch` in Codex or `~/.claude/skills/skillsearch` in Claude Code. Keep the target project as the working directory.

For a previous-chat question follow the shared history instructions first, applying this category. Answer a lookup without changing the project.

Use the selected skills, prompts or active integrations to implement and verify the requested outcome in this turn. Respect requests for research alone. Do not invoke another shortcut or hand off to a new session.
