# skillsearch

Find a skill from an earlier chat or choose skills, prompts and plugins for the project open in Codex or Claude Code. **By default, the assistant finds the method, applies it to the active project and checks the result in the same turn.** You can say “find the skill we used for the sliding filter” and the assistant will adapt it to the filter already in your project.

For a read-only answer, say **“lookup only”** or **“just tell me the name, no edits.”** You can also request a download, installation or plan only. If the current project has several plausible targets, the assistant asks which one you mean before editing.

## Install

Requires Python 3.9 or later. Run from a terminal on macOS or Linux. Review the files before installing.

```sh
git clone https://github.com/salmanshabi/skillsearch.git
cd skillsearch
python3 -I install.py
```

This installs the main skill and six shortcuts into [Codex](https://developers.openai.com/codex/skills/) under `~/.agents/skills` and [Claude Code](https://code.claude.com/docs/en/skills) under `~/.claude/skills`. Use `--host codex` or `--host claude` to install one. Start a new session in your project if the commands are missing. The installer preserves existing edits and does not require a package manager, API key or account with a library provider.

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

## Find a skill from earlier chats

All seven commands support history. Specify “in this project” or “across my chats” and describe the result in your own words. A lookup uses local Codex and Claude Code session files on this machine. It looks for successful tool invocations and reads of `SKILL.md` near matching user requests. A mention or request counts as weaker evidence. A successful read alone cannot establish how thoroughly the instructions were followed.

The helper reads history only through its `history` command. It returns names, evidence labels, host, session file date, matched terms, matching catalogue keys and relative locations of installed instructions on the target host. It does not return transcripts, build a chat index or contact a network service. The host assistant can see the returned results. Avoid sensitive terms in search queries.

Local JSONL files live under `$CODEX_HOME/sessions`, `$CODEX_HOME/archived_sessions` and `$CLAUDE_CONFIG_DIR/projects`. Defaults use `~/.codex` and `~/.claude`. Deleted, cloud-only and inaccessible chats are unavailable. Large records, unsupported log formats, indirect tool calls and implicit skill usage may be missed. Matching uses words, aliases and nearby requests. Try a distinctive noun from the original task.

## Bring your own library

The [starter catalogue](skills/skillsearch/references/starter.json) contains six original skills, two prompts and two plugin references. It works offline. The repository contains no private library or credentials.

Copy the starter JSON to a path outside your project. Edit its `resources` list and set the path in your shell, or pass `--library /absolute/path/to/my-library.json` to the installer. Only the path is stored in `~/.config/skillsearch/library`. Changes to the library take effect on the next call.

```sh
cp skills/skillsearch/references/starter.json "$HOME/my-library.json"
export SKILLSEARCH_LIBRARY="$HOME/my-library.json"
```

Each record needs a title, type, summary and categories. A skill has a lowercase slug and a Markdown body. A prompt has a slug, prompt text and optional interaction. A plugin uses its marketplace name as the title and includes `market` and `repo`. Use `keywords` for alternate search terms. Only use resources you trust and have permission to share.

The helper also supports compatible NEXT offline HTML exports. The optional `--live HTTPS_URL` mode needs an authorized NEXT-format endpoint, Node.js and a hidden interactive password prompt. It cannot read ordinary websites. Never put a password in command arguments, configuration, chat or the repository.

### Install from a protected library

Use the command supplied by the library, or extract its team ZIP and run `python3 -I install.py --host both` inside the extracted folder. A team ZIP can include a `library-url.txt` containing only its HTTPS endpoint. A public checkout uses the starter catalogue unless you configure a source.

For a compatible encrypted endpoint you administer, the equivalent command is

```sh
python3 -I install.py --host both --sync-library https://example.org/library/
```

Use a trusted terminal with Python 3.9+ and Node.js 20+. Enter the password once at the hidden prompt. The installer decrypts the catalogue on this machine and downloads the packages. It stores neither the password nor the package keys. Searches and packaged installs then work offline. External services and repository clones still require access to their providers.

**Keep the offline copy private.** The unencrypted catalogue and packages are stored in `~/.config/skillsearch/full-library.html` with owner-only file permissions. Keep this file out of shared folders. Both apps use the path in `~/.config/skillsearch/library`. Configuring this source replaces the previous default path and leaves the previous source file alone. Unset `SKILLSEARCH_LIBRARY` if it overrides your default.

Rerun the same command to refresh. A failed unlock or interrupted download leaves the previous copy intact. Removing the local copy and its configuration requires deleting both files above. Revoking website access does not erase existing offline copies.

## How it works

The assistant reviews the task and current source, identifies where the technique belongs, and reads the best matching instructions. It can reuse locally installed skills even when they are missing from the catalogue. It adapts the method to the current framework, brand, content and behavior, then checks the changes using project tests or a preview. Follow-up requests keep using the relevant guidance. There is no background process.

- `apply` installs individual skills and prompt bundles under the current project's `.agents/skills` or `.claude/skills`. It reuses matching files and refuses to replace differing ones. Keep private bundles out of commits.
- Plugin lookups can return local guidance. A source checkout does not grant access to a plugin runtime. Native tools, sign-in, compatibility and permission still matter. Claude Code can install a supported plugin at local scope with the explicit `--install-plugin` option. Codex uses its native plugin manager.
- `clone` uses Git for shallow public GitHub checkouts under `.skillsearch/sources`. It reuses existing copies without pulling over edits. Private prompt bundles and skills without a repository use their packaged version. Review source and licenses before running code.

## Use the helper directly

Run these from the project you want to change. For Claude Code, use the corresponding `~/.claude` path and `--host claude`. These examples assume the starter catalogue. The Python helper handles discovery and package setup. Use the skill inside Codex or Claude Code for the assistant to make and verify project edits.

```sh
helper="$HOME/.agents/skills/skillsearch/scripts/skillsearch.py"
python3 -I "$helper" --host codex status
python3 -I "$helper" --host codex search "product viewer" --category 3d
python3 -I "$helper" --host codex show prompt:assembly-view
python3 -I "$helper" --host codex apply prompt:assembly-view
python3 -I "$helper" --host codex history "glass viewer" --scope all --category 3d
```

History defaults to the current project and checks the 200 most recent files across both hosts. Use `--source claude` or `--source codex` to narrow it. Use `--max-files 0` for an exhaustive local scan. To override the library for one run, put `--library /absolute/path/to/file.json` before the action. The command line takes precedence over the environment, then the config file, then the starter.

## Maintenance

Run `python3 -I tests/test_skillsearch.py -v` from the checkout for offline tests with synthetic conversations and an isolated home directory. To uninstall, remove the seven listed folders from the chosen personal skills directory and optionally remove `~/.config/skillsearch/library`. To update, move existing versions aside first, pull changes and run the installer again. Project files and private libraries are independent of the installer.

[MIT](LICENSE) covers this repository. External skills, plugins, data and media retain their own licenses.
