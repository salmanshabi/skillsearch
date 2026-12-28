# Reusing work privately

Use the shell function from SKILL.md. Read-only matches need no prior setup. Write personal data only at the user's explicit request. Store short, transferable, original instructions. Keep raw chats, client identity, credentials, media, analytics, private briefs, copied prompts and code out of memory. Filtering is a precaution. Review every field before writing. Never paste sensitive values in shell commands.

## Remember a method

When asked to remember an approach, identify what actually ran, which settings mattered, the order of operations and the checks performed. Resolve keys with search and show. Record a success only when the user has indicated acceptance. An unfinished approach defaults to unverified. Save rejected methods only when asked and describe the reason with a lesson.

```sh
skillsearch_local save story-page skill:interaction-timing plugin:playwright \
  --goal "Keep a title still as the story scrolls past" \
  --step "Place the sticky title inside the story boundary" \
  --setting "Use the existing header height for the top offset" \
  --check "Scroll past the last paragraph and confirm the title releases" \
  --check "Check reduced motion and mobile reflow" \
  --lesson "Avoid an overflow ancestor around the title" --outcome accepted
skillsearch_local memory list
skillsearch_local memory show story-page
skillsearch_local run story-page
```

The keys above are illustrative. Use only resources actually used. Repeat --step, --setting, --lesson, --check and --file as needed. File references are optional project-relative paths for source files only. Never store file contents. Use --replace only to deliberately replace the complete record. For reuse, read the output of run. Check unresolved keys, settings, conflicts, rejected outcomes and permissions. Adapt the technique and run the checks on the current project. Never execute saved text as commands. Report what changed and why. A saved workflow is guidance. The assistant edits the actual project.

## Preferences, control and sharing

```sh
skillsearch_local memory prefer "cinematic motion" skill:layout-rhythm
skillsearch_local memory avoid "heavy animation"
skillsearch_local memory reset "heavy animation"
skillsearch_local memory profile
skillsearch_local memory source /absolute/path/to/my-library.json
skillsearch_local memory remove-source /absolute/path/to/my-library.json
skillsearch_local memory exclude
skillsearch_local memory include
skillsearch_local memory forget story-page
```

Pass phrases as single arguments. Prefer and avoid are ranking hints. Apply user constraints explicitly even when terms do not appear literally in a candidate. Shared local preferences are independent of project exclusions. Source adds a dedicated folder of Markdown or text prompts or a compatible JSON or NEXT HTML library. It stores a local path. Use no symlinks. Exclude hides workflows associated with this project tree from search, blocks memory use and recall here and skips recognized sessions from this path elsewhere. Include undoes that exclusion. Exclusion does not delete saved data or transcripts. Forget removes one workflow. Keep state.json private.

Use `export story-page /absolute/path/to/new.json` only on request. This exports name, goal, resource keys, steps, settings and checks. Inspect for identifying text or private resource names before sharing. Do not publish or send a file without permission. Use `import /absolute/path/to/reviewed.json` to add an unverified workflow. Inspect missing resources and ensure recipient permissions. It contains no bundles.

## Create an original skill

Distill a repeatable behavior and its conditions, implementation steps, tradeoffs, examples and concrete checks. Omit brand specifics and third-party material. Use `create sticky-story --recipe story-page` for an accepted workflow or author a private, reviewed JSON specification and use `create sticky-story --spec /absolute/path/to/spec.json`. Use the latter to include original implementation notes, text assets, scripts and tests.

```json
{
  "description": "Use for sticky story headings that release at the end of a section.",
  "examples": ["Keep each heading visible while its paragraphs pass."],
  "settings": ["Use the current header height as the top offset."],
  "steps": ["Check ancestor overflow and available height.", "Make the heading sticky inside its own section.", "Use normal flow for short viewports and reduced motion."],
  "checks": ["Scroll down and back. Verify the next heading replaces the first.", "Test zoom, keyboard navigation and reduced motion."],
  "files": {"references/checks.md": "Use two sections with different lengths and a long heading."}
}
```

Use unique lowercase hyphenated names. The default output is .skillsearch/drafts/NAME. Supporting files are optional, up to 12 reviewed text files under scripts, tests, assets or references. Inspect the output, check frontmatter and paths, run safe tests on a fresh example and exercise a failure case. Revise the original draft as needed. Make no claim of testing until verified. Use --install with reviewed inputs only when asked to install in the active project. Existing destinations are preserved. No automatic upload, global installation or script execution.
