# skillsearch

Find a skill from an earlier chat or choose skills, prompts and plugins for the project open in Codex or Claude Code. **By default, the assistant finds the method, applies it to the active project and checks the result in the same turn.** You can say “find the skill we used for the sliding filter” and the assistant will adapt it to the filter already in your project.

For a read-only answer, say **“lookup only”** or **“just tell me the name, no edits.”** You can also request a download, installation or plan only. If the current project has several plausible targets, the assistant asks which one you mean before editing.

## Describe what you want

> Keep the title still while the story moves past it.

The assistant understands this as pinned scrolling. It checks local skills for that behavior, looks at the current page, chooses compatible tools, then builds and tests the effect. If you already built it elsewhere, try **“Find what we used in another chat when the words came in one at a time. Use it for the headings here.”**

Discovery is local. The helper searches the configured catalogue, installed skills, prompt files and plugin metadata. It uses behavior patterns, term weighting, saved outcomes and project signals. The assistant handles unfamiliar wording and visual interpretation, then tries alternative descriptions if needed. There is no web search for new skills, hosted search service or required embedding model. Your assistant still operates under its own data settings. Cloning a known repository, refreshing an authorized source or working through a plugin may require a connection.

## Install

Requires Python 3.9 or later. Run from a terminal on macOS or Linux. Review the files before installing.

```sh
git clone https://github.com/salmanshabi/skillsearch.git
cd skillsearch
python3 -I install.py --upgrade
```

This installs the main skill and fourteen shortcuts into [Codex](https://developers.openai.com/codex/skills/) under `~/.agents/skills` and [Claude Code](https://code.claude.com/docs/en/skills) under `~/.claude/skills`. Use `--host codex` or `--host claude` to install one. Start a new session in your project if the commands are missing. The installer preserves existing edits and does not require a package manager, API key or account with a library provider.

## Try it

In Codex use `$skillsearch`. In Claude Code use `/skillsearch`. Add a category when you know the discipline.

```text
$skillsearch Find the skill I used in an earlier chat for that rotating glass product viewer.
/skillsearch-motion Find the skill I used for the reversible menu animation.
$skillsearch-3d Lookup only. Which skills did I use for the glass viewer? No edits.
$skillsearch-dev Reproduce the checkout bug, fix it and add a regression test.
/skillsearch-design Polish the type hierarchy on the pricing page without changing the brand.
```

| Command name | Focus |
| --- | --- |
| `skillsearch` | All categories and mixed projects |
| `skillsearch-design` | Interfaces, typography, layout and identity |
| `skillsearch-dev` | Features, debugging, integrations and tests |
| `skillsearch-motion` | Animation, transitions and interactions |
| `skillsearch-3d` | WebGL, Three.js, materials and rendering |
| `skillsearch-video` | Compositions, captions and video output |
| `skillsearch-marketing` | Positioning, campaigns, launch copy and brand voice |
| `skillsearch-recall` | Find the method behind a previous result and adapt it here |
| `skillsearch-visual` | Interpret a supplied screenshot or video and match the observed behavior |
| `skillsearch-audit` | Check a project for likely issues and map them to resources |
| `skillsearch-stack` | Combine tools in a workable order, flag conflicts and check for gaps |
| `skillsearch-save` | Save the method, settings, outcome and checks when requested |
| `skillsearch-create` | Turn an approved method into a reusable skill with optional supporting files |
| `skillsearch-memory` | Manage workflows, preferences, sources and project exclusions |
| `skillsearch-doctor` | Inspect files, local inventory, dependencies and unavailable saved resources |

## Reuse a result across projects

```text
$skillsearch My checkout forgets everything when I go back. Fix it and test it.
/skillsearch-visual Use the scrolling behavior from this clip on our case studies.
$skillsearch-stack Plan only. What could build the moving background and test it?
/skillsearch-save Save the approach we just approved as story-page. Keep the touch fallback.
$skillsearch Use story-page for the new portfolio. Preserve its typography.
/skillsearch-create Make the approved story-page method into an original reusable skill.
$skillsearch-memory Prefer our existing motion tools. Avoid adding a second runtime.
/skillsearch-audit Check this page for phone layout problems and fix confirmed issues.
$skillsearch-doctor Check my library and shortcuts.
```

Memory is opt-in. The helper writes explicit choices to an owner-only local file at `~/.config/skillsearch/state.json`. An accepted workflow can be used again by name or description. A rejected approach informs later recommendations. Saved settings are hints and a current request takes priority. No raw chat archive is stored by the helper. Exclude a project to suppress associated workflows and identifiable chat records. Forget removes a saved workflow. See [private workflows and authoring](skills/skillsearch/references/workflows.md) for details on sharing edited recipes, controlling preferences and generating tested drafts.

Visual matching uses the assistant's vision capabilities. Optional FFmpeg and FFprobe can extract sample frames from a local clip. A still image cannot establish timing or prove which tool was used. Audits use bounded static checks and need confirmation on the running project. The assistant uses local alternatives and flags missing specialists. Read [visual matching and diagnostics](skills/skillsearch/references/tools.md) for the scope of these tools.

## Find a skill from earlier chats

The main command, all six category shortcuts and the recall shortcut support history. Specify “in this project” or “across my chats” and describe the result in your own words. A lookup uses local Codex and Claude Code session files on this machine. It looks for successful tool invocations and reads of `SKILL.md` near matching user requests. A mention or request counts as weaker evidence. A successful read alone cannot establish how thoroughly the instructions were followed.

The helper reads history only through `recall` or `history`. It returns names, evidence labels, host, session file date, matched terms, matching catalogue keys and relative locations of installed instructions on the target host. It does not return transcripts, build a chat index or contact a network service. The host assistant can see the returned results. Avoid sensitive terms in search queries.

Local JSONL files live under `$CODEX_HOME/sessions`, `$CODEX_HOME/archived_sessions` and `$CLAUDE_CONFIG_DIR/projects`. Defaults use `~/.codex` and `~/.claude`. Deleted, cloud-only and inaccessible chats are unavailable. Large records, unsupported log formats, indirect tool calls and implicit skill usage may be missed. Matching uses words, related behaviors, aliases and nearby requests. Try a distinctive noun from the original task.

## Bring your own library

The [starter catalogue](skills/skillsearch/references/starter.json) contains six original skills, two prompts and two plugin references. It works offline. The repository contains no private library or credentials.

The helper also checks user and project skills under `.agents`, `.codex` and `.claude`, standard plugin caches with manifests, dedicated prompt folders under those roots, `.skillsearch/prompts` in the project and `~/.config/skillsearch/prompts`. Local text prompts are indexed by file name and optional frontmatter. It skips symlinks and examines up to 1,024 entries per directory. Use `memory source` to register additional prompt directories or catalogues. Matching keys retain the primary catalogue as the source of the bundle. Local copies are listed separately. A bundled regression procedure remains available when a custom catalogue lacks one.

Copy the starter JSON to a path outside your project. Edit its `resources` list and set the path in your shell, or pass `--library /absolute/path/to/my-library.json` to the installer. Only the path is stored in `~/.config/skillsearch/library`. Changes to the library take effect on the next call.

```sh
cp skills/skillsearch/references/starter.json "$HOME/my-library.json"
export SKILLSEARCH_LIBRARY="$HOME/my-library.json"
```

Each record needs a title, type, summary and categories. A skill has a lowercase slug and a Markdown body. A prompt has a slug, prompt text and optional interaction. A plugin uses its marketplace name as the title and includes `market` and `repo`. Use `keywords` for alternate search terms. Only use resources you trust and have permission to share.

The helper also supports compatible NEXT offline HTML exports. The optional `--live HTTPS_URL` mode needs an authorized NEXT-format endpoint, Node.js and a hidden interactive password prompt. It cannot read ordinary websites. Never put a password in command arguments, configuration, chat or the repository.

### Install from a protected library

Use the command supplied by the library, or extract its team ZIP and run `python3 -I install.py --host both --upgrade` inside the extracted folder. A team ZIP may include a small launcher that fetches the current source when run, or a complete checkout with a `library-url.txt` endpoint. A public checkout uses the starter catalogue unless you configure a source.

For a compatible encrypted endpoint you administer, the equivalent command is

```sh
python3 -I install.py --host both --upgrade --sync-library https://example.org/library/
```

Use a trusted terminal with Python 3.9+ and Node.js 20+. Enter the password once at the hidden prompt. The installer decrypts the catalogue on this machine and downloads the packages. It stores neither the password nor the package keys. Searches and packaged installs then work offline. External services and repository clones still require access to their providers.

**Keep the offline copy private.** The unencrypted catalogue and packages are stored in `~/.config/skillsearch/full-library.html` with owner-only file permissions. Keep this file out of shared folders. Both apps use the path in `~/.config/skillsearch/library`. Configuring this source replaces the previous default path and leaves the previous source file alone. Unset `SKILLSEARCH_LIBRARY` if it overrides your default.

Rerun the same command to refresh. A failed unlock or interrupted download leaves the previous copy intact. Removing the local copy and its configuration requires deleting both files above. Revoking website access does not erase existing offline copies.

## How it works

The assistant reviews the task and current source, identifies where the technique belongs, and reads the best matching instructions. It can reuse locally installed skills even when they are missing from the catalogue. It adapts the method to the current framework, brand, content and behavior, then checks the changes using project tests or a preview. Follow-up requests keep using the relevant guidance. There is no background process.

- `apply` installs individual skills and prompt bundles under the current project's `.agents/skills` or `.claude/skills`. It reuses matching files and refuses to replace differing ones. Keep private bundles out of commits.
- `apply KEY... --everywhere` installs chosen library skills and prompts under your personal `~/.agents/skills` or `~/.claude/skills` instead, so they work in every project. With `--host claude --install-plugin` it installs a supported plugin at user scope. Keep this to a few favourites. Delete a skill's folder to remove it.
- Plugin lookups can return local guidance. A source checkout does not grant access to a plugin runtime. Native tools, sign-in, compatibility and permission still matter. Claude Code can install a supported plugin at local scope with the explicit `--install-plugin` option. Codex uses its native plugin manager.
- `clone` uses Git for shallow public GitHub checkouts under `.skillsearch/sources`. It reuses existing copies without pulling over edits. Private prompt bundles and skills without a repository use their packaged version. Review source and licenses before running code.

## Use the helper directly

Run these from the project you want to change. For Claude Code, use the corresponding `~/.claude` path and `--host claude`. These examples assume the starter catalogue. The Python helper handles discovery and package setup. Use the skill inside Codex or Claude Code for the assistant to make and verify project edits.

```sh
helper="$HOME/.agents/skills/skillsearch/scripts/skillsearch.py"
python3 -I "$helper" --host codex doctor
python3 -I "$helper" --host codex stack "keep the heading still as I scroll"
python3 -I "$helper" --host codex audit
python3 -I "$helper" --host codex memory list
python3 -I "$helper" --host codex search "product viewer" --category 3d
python3 -I "$helper" --host codex show prompt:assembly-view
python3 -I "$helper" --host codex apply prompt:assembly-view
python3 -I "$helper" --host codex history "glass viewer" --scope all --category 3d
```

History defaults to the current project and checks the 200 most recent files across both hosts. Use `--source claude` or `--source codex` to narrow it. Use `--max-files 0` for an exhaustive local scan. To override the library for one run, put `--library /absolute/path/to/file.json` before the action. The command line takes precedence over the environment, then the config file, then the starter.

## Maintenance

Run `python3 -I -m unittest discover -s tests -v` from the checkout for offline tests with synthetic conversations and an isolated home directory. To uninstall, remove the fifteen listed folders from the chosen personal skills directory and review `~/.config/skillsearch` for any settings, private offline copy and memory you no longer need. To update from an earlier release, pull changes and run `python3 -I install.py --upgrade`. Each newly installed skill folder carries a small `.skillsearch-installed.sha256` receipt containing only a file fingerprint. The installer checks it before upgrades, recognizes older releases and refuses to replace modified installations. Review any differences and move a customized installation aside first. Project files and private libraries are independent of the installer.

[MIT](LICENSE) covers this repository. External skills, plugins, data and media retain their own licenses.
