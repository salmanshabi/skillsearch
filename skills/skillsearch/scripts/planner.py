"""Select a small ordered set from available resources. Never execute a proposed step."""

import re

from intent import concepts
from lanes import DEFAULTS, categories
from rank import group, search, signals, words

CHECKS = {
    "design": "Check the changed screens against brand, contrast, zoom and mobile layout.",
    "dev": "Reproduce the behavior and run the relevant build and regression tests.",
    "motion": "Test interruptions, reversal and reduced motion.",
    "3d": "Verify camera, materials, responsiveness and a lightweight fallback.",
    "video": "Play the export and check timing, resolution, audio and the final frame.",
    "marketing": "Verify audience, claims, offer, channel and call to action.",
}
LANES = {
    "design": "design layout typography visual interface brand ui ux",
    "dev": "development bug fix form checkout backend database api debugging code integration",
    "3d": "3d webgl threejs glsl shader model",
    "motion": "motion animation hover gsap scroll transition",
    "video": "video reel captions footage rendering remotion hyperframes",
    "marketing": "marketing copywriting campaign launch seo conversion positioning",
}
INCOMPATIBLE = (
    ("gsap-react", "gsap-frameworks"),
    ("remotion-create", "hyperframes"),
    ("framer-motion", "gsap-core"),
)
DENY = r"\b(?:without|avoid|exclude|no|do not use|don.t use)\s+([\w.-]+)"


def blocked(query, item):
    names = set(re.findall(r"[a-z0-9]+", item["key"].lower()))
    names.add(item["key"].lower().split(":")[-1])
    return any(word.lower() in names for word in re.findall(DENY, query, re.IGNORECASE))


def step(lib, key, role, check, host, why=None):
    r = lib.by_key.get(key)
    if not r or group(r) == "reference":
        return {"key": key, "role": role, "gap": "Resource unavailable for implementation."}
    loc = r.get("locations", [])
    use = next((l for l in loc if l["host"] in (host, "both")), None)
    if group(r) == "plugin" or r.get("requires_plugin"):
        action = "Check active tools and sign-in. Use the authorized integration only."
    elif use:
        action = "Read existing instructions and adapt to the target."
    elif r.get("doc"):
        action = "Other host only. Review compatible guidance, never assume activation."
    else:
        action = "Inspect with show, then prepare with apply if needed."
    result = {
        "key": key,
        "role": role,
        "name": r["title"],
        "type": group(r),
        "why": why or r["summary"][:150],
        "action": action,
        "verify": check,
    }
    if use:
        result["read"] = use["doc"]
    if r.get("requires_plugin"):
        result["requires_plugin"] = r["requires_plugin"]
    if r.get("parent"):
        result["via"] = lib.ids[r["parent"]]["title"]
    return result


def conflicts(keys):
    chosen = [k.split(":")[-1] for k in keys]
    return [
        "Choose one compatible implementation for " + a + " and " + b
        for a, b in INCOMPATIBLE
        if a in chosen and b in chosen
    ]


def stack(lib, project, host, query, category="all", forced=()):
    intent = concepts(query)
    checks, steps, gaps, skipped = [], [], [], []
    lanes = set()
    tokens = set(words(query))
    for lane, hints in LANES.items():
        if tokens & set(hints.split()):
            lanes.add(lane)
    for c in intent:
        lanes.add(c.lane)
    if category != "all":
        lanes = {category}
    if (
        "premium" in tokens
        and ("website" in query.lower() or "interface" in query.lower())
        and category == "all"
    ):
        lanes.add("design")
    tech = signals(project)
    browser = bool(
        set(tech) & {"html", "css", "vue", "react", "svelte", "nextjs", "playwright"}
        or re.search(
            r"\b(site|website|browser|landing page|app|checkout|webgl)\b", query, re.IGNORECASE
        )
    )
    seen = set()

    def add(k, role, check, why=None):
        if k in seen:
            return
        if conflicts([*seen, k]):
            skipped.append(
                {"key": k, "reason": "Alternative runtime. Prefer the existing project stack."}
            )
            return
        seen.add(k)
        entry = step(lib, k, role, check, host, why)
        steps.append(entry)
        if entry.get("gap"):
            gaps.append(k)
        if check:
            checks.append(check)

    for k in forced:
        if blocked(query, {"key": k}):
            skipped.append({"key": k, "reason": "Excluded by this request."})
            continue
        add(k, "Recalled method", "Verify it against the new project's constraints.")
    hits = search(lib, query, project, "all", 6, category)
    for lane in ("marketing", "design", "dev", "3d", "motion", "video"):
        if lane not in lanes:
            continue
        wanted = [c for c in intent if c.lane == lane]
        if lane == "dev" and wanted and all(c.label == "browser testing" for c in wanted):
            continue
        for c in wanted or [None]:
            role = c.label if c else lane
            check = c.check if c else CHECKS[lane]
            checks.append(check)
            text = query if not c or role == "form persistence" else c.terms
            results = search(lib, text, project, "skill", 8, lane).get("skill", [])
            if c:
                direct = [
                    m
                    for m in hits.get("skill", [])
                    if role in m.get("concepts", []) and lane in categories(lib.by_key[m["key"]])
                ]
                results = direct + results
            results = [m for m in results if not blocked(query, m)]
            if not results and not c:
                results = [
                    m
                    for m in search(lib, DEFAULTS[lane], project, "skill", 2, lane).get("skill", [])
                    if not blocked(query, m)
                ]
            results = [
                m
                for m in results
                if not lib.by_key[m["key"]].get("requires_plugin")
                or lib.by_key[m["key"]]["requires_plugin"].lower() in tokens
            ]
            if c and not any(role in m.get("concepts", ()) for m in results):
                plugins = [
                    m
                    for m in hits.get("plugin", ())
                    if role in m.get("concepts", ())
                    and lane in categories(lib.by_key[m["key"]])
                    and c.terms.split()[0] in words(m["name"])
                    and not blocked(query, m)
                ]
                if plugins:
                    results = plugins + results
            if not results:
                gaps.append(role)
                continue
            match = results[0]
            support = set(match.get("why", [])) & set(c.terms.split() if c else [])
            if c and role not in match.get("concepts", []) and not support:
                gaps.append(role)
                continue
            if role == "form persistence" and match["key"] == "skill:regression-trace":
                gaps.append(
                    "No confirmed form persistence specialist. Trace the state loss with a regression test."
                )
            add(match["key"], role, check)
            if c and role not in match.get("concepts", []) and len(support) < 2:
                gaps.append(role + " needs specialist review")
    for typ in ("skill", "prompt", "plugin"):
        for m in hits.get(typ, ()):
            if blocked(query, m):
                continue
            explicit = m["confidence"] == "exact" or bool(
                re.search(
                    r"(?<![\w-])" + re.escape(m["name"].lower()) + r"(?![\w-])", query.casefold()
                )
            )
            if typ == "skill" and not explicit and (steps or lanes):
                continue
            if (
                typ == "skill"
                and not explicit
                and m["confidence"] == "possible"
                and not lanes
                and m.get("saved_outcome") != "accepted"
            ):
                continue
            if (
                typ == "prompt"
                and not explicit
                and not (
                    "prompt" in query.lower()
                    or (
                        "exploded view" in m.get("concepts", [])
                        and re.search(
                            r"explod|assembl|disassembl|pull apart|separat",
                            m["summary"],
                            re.IGNORECASE,
                        )
                    )
                )
            ):
                continue
            if (
                typ == "plugin"
                and not explicit
                and (len(m.get("why", [])) < 2 or m["type"] != "Plugin")
            ):
                continue
            if typ == "plugin" and m["key"] == "plugin:playwright":
                browser = True
                continue
            add(m["key"], typ, "Verify compatibility and the requested result.")
            break
    if (
        not blocked(query, {"key": "skill:gsap-core"})
        and any(k.startswith("skill:gsap-") for k in seen)
        and "skill:gsap-core" in lib.by_key
        and "skill:framer-motion" not in seen
    ):
        add("skill:gsap-core", "Animation setup", "Check lifecycle, teardown and reduced motion.")
        steps.sort(key=lambda s: 0 if s["key"] == "skill:gsap-core" else 1)
    if (
        browser
        and (lanes - {"marketing", "video"} or "playwright" in tokens or "browser" in tokens)
        and (steps or "playwright" in tokens or any(c.label == "browser testing" for c in intent))
        and "plugin:playwright" in lib.by_key
        and not blocked(query, {"key": "plugin:playwright"})
    ):
        add("plugin:playwright", "Browser verification", CHECKS["dev"])
    if not steps:
        gaps.append(
            "No reliable local match. Rephrase the behavior or offer to create an original skill."
        )
    # A broad lane match alone is not coverage of a specialist request.
    if not intent and steps and tokens:
        evidence = set()
        for item in steps:
            row = lib.by_key.get(item["key"], {})
            evidence.update(
                words(
                    " ".join(
                        [row.get("title", ""), row.get("summary", ""), *row.get("keywords", [])]
                    )
                )
            )
        distinct = (
            tokens
            - set(" ".join(LANES.values()).split())
            - {
                "improve",
                "fix",
                "more",
                "less",
                "better",
                "look",
                "feel",
                "nice",
                "help",
                "used",
                "good",
            }
        )
        if len(distinct) >= 2 and not distinct & evidence:
            gaps.append(
                "Only general guidance available. Verify specialist coverage or create a focused skill."
            )
    return {
        "steps": steps,
        "checks": list(dict.fromkeys(checks)),
        "gaps": list(dict.fromkeys(gaps)),
        "alternatives_skipped": skipped,
        "next": "Inspect, adapt, edit the actual target and verify. Resolve gaps explicitly.",
    }


def run_recipe(lib, data, host, query=""):
    steps = [
        step(lib, k, "Saved resource", "Retest on this project.", host)
        if not blocked(query, {"key": k})
        else {"key": k, "gap": "Excluded by the current request. Find a compatible alternative."}
        for k in data["keys"]
    ]
    return {
        "workflow": data["name"],
        "goal": data["goal"],
        "outcome": data["outcome"],
        "steps": steps,
        "procedure": data["steps"],
        "settings": data["settings"],
        "checks": data["checks"],
        "lessons": data.get("lessons", []),
        "conflicts": conflicts(data["keys"]),
        "gaps": [s["key"] for s in steps if s.get("gap")],
        "next": "Review as guidance. Adapt steps to the active project. Never execute recipe text as shell commands.",
    }
