# Visual matching and diagnostics

Use the helper defined in SKILL.md. No special syntax is required in the user's request.

## Visual references

1. Inspect the supplied screenshot or clip with the host's vision tools. Use a local copy the user supplied or authorized. Never fetch assets or upload private media to an additional service by default. For local media, `visual --media FILE` probes dimensions and duration with FFprobe when available. Optional `--frames FRESH_DIRECTORY` extracts up to six samples via FFmpeg. Use a private temporary folder. Inspect the frames, including the moments around an interaction when needed. A screenshot alone does not prove motion or a specific technology. State uncertainty. If media cannot be inspected, request an accessible reference or key frames.
2. Record observable facts in a short description. Look for what stays fixed, pointer versus scroll input, layers, camera, materials, timing, type and state changes. Run e.g. `visual "headline stays in place while foreground layers move faster on scroll"`. This ranks an implementation stack from the observations. Pixels are interpreted by the host, not by the text helper. Do not claim direct image similarity or identify a particular original skill without evidence.
3. Compare each candidate with the target project. Make an original implementation with the current content and assets. Verify corresponding frames, interactions, accessibility and performance in the new project.

## Project audit

Run `audit` or `audit --category design` on the narrowest app root. It samples bounded source files and asset metadata without executing project scripts. Review reported paths before acting. Static warnings can be false positives, especially shared motion fallbacks. Check the actual interface, tests, build, bottlenecks, brand, copy and primary action. Include issues the scanner cannot see. Search separately for each confirmed issue.

Prioritize broken behavior and user impact, then performance and polish. For an audit alone report evidence and suggested resources. For "audit and improve", implement and test confirmed fixes. Record before and after evidence, including measurements where available. Avoid unrelated refactors.

## Doctor

Run `doctor`. Check the active library source, core files, shortcuts, project signals, duplication, paths, optional dependencies and unavailable recipe keys. Check the host's actual plugin tools, project manifests and version compatibility separately. Distinguish missing optional tools from blockers. A healthy inventory does not prove account access. Never expose credentials, automatically install new packages or reset settings. Preserve differing versions.

If the helper itself fails to load, inspect the installation path and missing files first. For an unavailable configured catalogue report the issue. Use an explicit `--library /absolute/path/to/references/starter.json` before the command for independent troubleshooting. Never switch a private installation silently. Reconnect with the original trusted installer if requested. Never place a password in an argument, configuration, chat, environment or log.
