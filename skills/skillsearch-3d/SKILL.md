---
name: skillsearch-3d
description: Use when the user calls skillsearch-3d or explicitly requests a library or previous skill search focused on 3D, WebGL, Three.js and shaders. Find the relevant method and immediately adapt, implement and verify it in the current project by default.
---

# skillsearch-3d

Keep the user's request and active project. Start the search with `--category 3d`.

Match the renderer, assets and target devices. Check camera, scale, lighting, interaction, resource disposal, resize, frame cost and fallback behavior.

Read [the shared skillsearch instructions](../skillsearch/SKILL.md) relative to this shortcut's folder and follow the full workflow directly. Use `../skillsearch/scripts/skillsearch.py` from the same installation. If needed, locate the companion directory at `~/.agents/skills/skillsearch` in Codex or `~/.claude/skills/skillsearch` in Claude Code. Keep the target project as the working directory.

For previous work, follow the shared history steps. Treat “find the skill we used” as a request to use it here. Read the selected instructions and apply the technique to the current project in this turn, preserving its existing conventions. Check the actual result before reporting. Finding, installing or downloading a resource is an intermediate step.

Respect explicit limits such as “lookup only” or “no edits”. Follow the shared target selection rules when the scope is unclear. Do not invoke another shortcut or hand off to a new session.
