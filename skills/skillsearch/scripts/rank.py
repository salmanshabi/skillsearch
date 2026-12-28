"""Bounded project signals and field-weighted search. No package scripts, network or secrets."""

import collections
import json
import math
import re
import unicodedata

from intent import OPERATIONS, affinity, concepts, enrich
from lanes import DEFAULTS, categories
from library_next import key

IGNORE = set(
    [
        "keep",
        "everything",
        "while",
        "past",
        "it",
        "something",
        "thing",
        "as",
        "like",
        "that",
        "in",
        "when",
        "all",
        "them",
        "at",
        "over",
        "then",
        "also",
        "go",
        "goes",
        "went",
        "down",
        "up",
        "do",
        "same",
        "here",
        "there",
        "just",
        "through",
        "out",
        "some",
        "from",
        "did",
        "work",
        "worked",
        "am",
        "if",
        "without",
        "which",
        "give",
        "too",
        "a",
        "about",
        "add",
        "an",
        "and",
        "application",
        "app",
        "are",
        "as",
        "at",
        "be",
        "best",
        "between",
        "build",
        "by",
        "can",
        "change",
        "create",
        "current",
        "develop",
        "do",
        "exact",
        "existing",
        "file",
        "find",
        "for",
        "from",
        "get",
        "give",
        "help",
        "how",
        "i",
        "implement",
        "in",
        "into",
        "is",
        "it",
        "library",
        "like",
        "make",
        "me",
        "my",
        "need",
        "new",
        "of",
        "on",
        "or",
        "our",
        "page",
        "please",
        "project",
        "put",
        "resource",
        "resources",
        "search",
        "set",
        "site",
        "setup",
        "should",
        "skill",
        "skills",
        "skillsearch",
        "something",
        "that",
        "the",
        "them",
        "these",
        "this",
        "to",
        "up",
        "use",
        "using",
        "want",
        "we",
        "web",
        "website",
        "what",
        "which",
        "with",
        "work",
        "would",
        "you",
        "your",
        "plugin",
        "plugins",
        "prompt",
        "prompts",
    ]
)
ALIASES = {
    "three": "threejs",
    "r3f": "threejs",
    "greensock": "gsap",
    "scrolling": "scroll",
    "animations": "animation",
    "animated": "animation",
    "animate": "animation",
    "forms": "form",
    "payments": "payment",
    "shaders": "shader",
    "landingpage": "landing",
    "reactjs": "react",
    "webgl2": "webgl",
    "designs": "design",
    "rails7": "rails",
    "workers": "worker",
    "deploying": "deploy",
    "deployment": "deploy",
    "deployments": "deploy",
    "integrate": "integration",
    "tests": "test",
    "testing": "test",
    "videos": "video",
    "products": "product",
    "racing": "racer",
    "racers": "racer",
    "marbled": "marbling",
    "scrolltriggerjs": "scrolltrigger",
    "debugging": "debug",
    "optimizing": "optimize",
    "optimise": "optimize",
    "bugs": "bug",
    "perf": "performance",
    "components": "component",
    "interfaces": "interface",
    "layouts": "layout",
    "campaigns": "campaign",
}
CUES = {
    "webgl": ["threejs", "shader"],
    "threejs": ["webgl", "3d"],
    "scroll": ["scrolltrigger", "gsap"],
    "scrolltrigger": ["gsap", "scroll"],
    "cinematic": ["motion", "animation"],
    "animation": ["motion"],
    "motion": ["animation"],
    "checkout": ["stripe", "payment"],
    "payment": ["stripe", "checkout"],
    "postgresql": ["postgres"],
    "database": ["postgres"],
    "inertia": ["rails"],
    "wrangler": ["cloudflare"],
    "accessibility": ["accessible"],
    "performance": ["optimize"],
    "hover": ["interaction"],
    "typography": ["type", "font"],
    "racer": ["racing", "speed", "airframe"],
    "jet": ["racer"],
    "dance": ["dancer", "choreography"],
    "marble": ["marbling"],
    "space": ["orbital"],
    "stripe": ["payment"],
    "debug": ["error"],
    "nextjs": ["vercel", "react"],
    "dev": ["development"],
    "polish": ["design", "typography"],
    "bug": ["debug", "error"],
    "optimize": ["performance"],
    "transitions": ["animation", "motion"],
}
TYPES = {
    "Skill": "skill",
    "Prompt": "prompt",
    "Plugin": "plugin",
    "Included skill": "plugin",
    "Agent": "plugin",
    "Command": "plugin",
}


def words(s):
    s = unicodedata.normalize("NFKC", s).lower()
    s = re.sub(r"\bnext[. ]js\b", "nextjs", s)
    s = re.sub(r"\b(three|vue|react|node|nuxt)\.js\b", r"\1", s)
    return [ALIASES.get(w, w) for w in re.findall(r"[^\W_]+", s) if w not in IGNORE and len(w) > 1]


def signals(path):
    found = set()

    def text(name):
        f = path / name
        if f.is_file() and not f.is_symlink() and f.stat().st_size <= 256 * 1024:
            return f.read_text(errors="replace")
        return ""

    try:
        package = json.loads(text("package.json") or "{}")
        for group in ("dependencies", "devDependencies", "peerDependencies"):
            if isinstance(package, dict) and isinstance(package.get(group), dict):
                for name in package[group]:
                    if name in ("@react-three/fiber", "@react-three/drei"):
                        found.update(("threejs", "react", "fiber"))
                    elif name.startswith("@inertiajs/"):
                        found.add("inertia")
                    elif name.startswith("@cloudflare/"):
                        found.add("cloudflare")
                    elif name.startswith("@supabase/"):
                        found.add("supabase")
                    elif name.startswith("@stripe/"):
                        found.add("stripe")
                    elif name.startswith("@playwright/"):
                        found.add("playwright")
                    elif name.startswith("@remotion/"):
                        found.add("remotion")
                    elif name.startswith("@vercel/"):
                        found.add("vercel")
                    elif name.startswith("@gsap/"):
                        found.add("gsap")
                    elif name == "next":
                        found.add("nextjs")
                    elif name in (
                        "nuxt",
                        "react",
                        "vue",
                        "svelte",
                        "three",
                        "playwright",
                        "gsap",
                        "remotion",
                        "stripe",
                        "framer-motion",
                        "motion",
                        "posthog-js",
                        "typescript",
                        "vite",
                        "hyperframes",
                        "tailwindcss",
                        "astro",
                        "wrangler",
                        "firebase",
                        "electron",
                        "@sentry/nextjs",
                    ):
                        found.update(words(name))
    except (ValueError, TypeError):
        pass
    gemfile = text("Gemfile")
    for dep, name in (
        ("rails", "rails"),
        ("inertia_rails", "inertia"),
        ("alba", "alba"),
        ("stripe", "stripe"),
    ):
        if re.search(r"""(?m)^\s*gem\s+['"]""" + dep + r"""['"]""", gemfile):
            found.add(name)
    for file, tag in [
        ("wrangler.toml", "cloudflare worker wrangler"),
        ("wrangler.jsonc", "cloudflare worker wrangler"),
        ("wrangler.json", "cloudflare worker wrangler"),
        ("vercel.json", "vercel"),
        ("components.json", "shadcn"),
        ("tsconfig.json", "typescript"),
        ("Cargo.toml", "rust"),
        ("go.mod", "go"),
        ("pyproject.toml", "python"),
        ("app/controllers/application_controller.rb", "rails"),
        ("artisan", "laravel"),
        ("playwright.config.ts", "playwright"),
        ("remotion.config.ts", "remotion"),
        ("index.html", "html"),
        ("index.htm", "html"),
        ("styles.css", "css"),
        ("supabase/config.toml", "supabase"),
        ("firebase.json", "firebase"),
    ]:
        if (path / file).is_file():
            found.update(tag.split())
    # Static demos frequently load libraries directly rather than via a package manager.
    html = text("index.html").lower()
    for needle, signal in (
        ("gsap", "gsap"),
        ("scrolltrigger", "scrolltrigger"),
        ("three.min", "threejs"),
        ("stylesheet", "css"),
        ("canvas", "canvas"),
    ):
        if needle in html:
            found.add(signal)
    return sorted(found)


def group(row):
    return TYPES.get(row["type"], "reference")


def compatible(row, title, q, ctx):
    # Avoid coincidental terms such as "test" recommending a different stack's framework.
    if row.get("family") in ("Inertia Rails", "layered-rails") or row["title"] == "layered-rails":
        if not (q | ctx) & {"inertia", "rails", "alba"} and (ctx or not q & title):
            return False
    if row.get("family") == "posthog" and not (ctx | q) & {
        "posthog",
        "analytics",
        "tracking",
        "experiment",
        "funnel",
        "retention",
        "conversion",
    }:
        if len(q & title) < 2:
            return False
    slug = row.get("slug") or ""
    if (slug.startswith("inertia-rails-") or slug in ("shadcn-inertia", "alba-inertia")) and not (
        q | ctx
    ) & {"rails", "inertia", "alba"}:
        return False
    if slug == "gsap-frameworks" and (q | ctx) & {"react", "nextjs"} and not q & {"svelte", "vue"}:
        return False
    if slug == "gsap-react" and (q | ctx) & {"svelte", "vue"} and not q & {"react", "nextjs"}:
        return False
    if slug == "turnstile-spin" and not (q | ctx) & {
        "cloudflare",
        "captcha",
        "turnstile",
        "spam",
        "bot",
    }:
        return False
    return True


def search(lib, query, project, kind, limit, category="all"):
    q = set(words(query))
    raw = query.strip().casefold()
    intent = concepts(query)
    mapped = {t for c in intent for t in c.terms.split()}
    preferences = getattr(lib, "preferences", {})
    feedback = getattr(lib, "feedback", {})
    ctx = set(signals(project))
    if not q and category in DEFAULTS:
        q = set(words(DEFAULTS[category])) | (ctx if category == "dev" else set())
    related = {v for t in q for v in CUES.get(t, [])} - q
    rows = []
    freq = collections.Counter()
    for row in lib.rows:
        if row.get("slug", row["title"]).casefold().split("-")[0] == "skillsearch":
            continue
        tags = categories(row)
        if category != "all" and category not in tags:
            continue
        fields = [
            row["title"],
            row.get("slug", "").removeprefix("next-"),
            row.get("method", ""),
            row.get("family", "").replace("NEXT Originals", ""),
            row.get("topic", ""),
            row.get("summary", ""),
            row.get("cue", ""),
        ]
        title = set(words(" ".join(fields[:3])))
        focus = set(words(" ".join(fields[3:5])))
        if row["type"] == "Prompt" and "3d" in tags:
            focus.add("3d")
        focus.update(words(" ".join(row.get("keywords", ()))))
        summary = set(words(" ".join(fields[5:])))
        detail = set(words(row.get("prompt", "")[:1150])) if row["type"] == "Prompt" else set()
        terms = title | focus | summary | detail
        # Project the catalogue into the same concept space as the query.
        if intent:
            # Only infer synonyms from descriptive prose, not a bag of unrelated title words.
            if "_concepts" not in row:
                row["_concepts"] = enrich(row.get("summary", ""))
            focus.update(row["_concepts"] & mapped)
            focus.update(set(OPERATIONS.get(row.get("slug"), "").split()) & mapped)
        freq.update(terms)
        rows.append((row, title, focus, summary, detail))
    ranked = collections.defaultdict(list)
    for r, title, focus, summary, detail in rows:
        cat = group(r)
        if kind != "all" and kind != cat:
            continue
        exact = raw in (
            key(r).casefold(),
            r["title"].casefold(),
            r["title"].split(":")[-1].casefold(),
            r.get("slug", "").casefold(),
        ) and bool(raw)
        if not exact and not compatible(r, title, q, ctx):
            continue
        pool = title | focus | summary
        learned = feedback.get(key(r), 0) >= 20
        if not exact and not learned and len(intent) == 1 and intent[0].label == "form persistence":
            if not (
                {"form", "checkout", "cart", "regression"} & pool
                and {
                    "persistence",
                    "recovery",
                    "debug",
                    "regression",
                    "state",
                    "retain",
                    "validation",
                }
                & pool
            ):
                continue
        boost, meanings = affinity(intent, title, pool, categories(r))
        overlap = q & (pool | detail)
        hint = related & (title | focus | summary)
        support = ctx & (title | focus | summary)
        if (
            not exact
            and not learned
            and not boost
            and not overlap
            and not hint
            and (q or not support)
        ):
            continue
        if (
            not exact
            and not learned
            and not boost
            and not ((overlap | hint) & (title | focus | summary))
            and len(overlap) < 2
            and q
        ):
            continue

        def weight(w):
            return 1 + math.log((len(rows) + 1) / (freq[w] + 1)) * 0.32

        score = 1000 if exact else 0
        for w in overlap:
            score += weight(w) * (
                7 if w in title else 4 if w in focus else 2.6 if w in summary else 0.75
            )
        score += sum((3 if w in title else 1.2) * weight(w) for w in hint)
        score += min(14, sum(4 if w in title else 2 if w in focus else 0.9 for w in support))
        if q:
            score += len(overlap) ** 1.5 * 3
            if not overlap:
                score *= 0.55
        if r["type"] == "Plugin":
            score += 1
        if (
            cat == "plugin"
            and not exact
            and not boost
            and r.get("parent")
            and q
            and not (q & (title | focus))
            and len(overlap) < 2
            and not (overlap and hint & title)
        ):
            continue
        if not exact:
            if r.get("requires_plugin") and r["requires_plugin"].casefold() not in q:
                score *= 0.40
                boost *= 0.33
            if r.get("host") and r["host"] not in ("both", getattr(lib, "target_host", None)):
                score *= 0.85
            operations = set(OPERATIONS.get(r.get("slug"), "").split())
            score += boost + min(22, 5 * len(mapped & operations))
            score += feedback.get(key(r), 0)
            for term, mode in preferences.items():
                if term.casefold() in (
                    key(r).casefold(),
                    r["title"].casefold(),
                    r.get("slug", "").casefold(),
                ) or (":" not in term and words(term) and set(words(term)) <= pool):
                    score += 7 if mode == "prefer" else -14
            if score <= 0 or (
                not learned
                and intent
                and not boost
                and len(overlap) < 2
                and not ((cat == "plugin" or hint) and q & title)
            ):
                continue
        ranked[cat].append((score, r, overlap, hint, support, meanings, exact))
    out = {}
    for cat in ("skill", "prompt", "plugin", "reference"):
        if kind not in ("all", cat):
            continue
        chosen = []
        parents = collections.Counter()
        for _score, r, overlap, hint, support, meanings, exact in sorted(
            ranked[cat], key=lambda i: -i[0]
        ):
            parent = lib.ids[r["parent"]] if "parent" in r else r
            if cat == "plugin" and parents[parent["id"]] >= 2:
                continue
            parents[parent["id"]] += 1
            item = {
                "key": key(r),
                "name": r["title"],
                "type": r["type"],
                "why": sorted(overlap),
                "concepts": meanings,
                "confidence": "exact"
                if exact
                else "strong"
                if meanings or len(overlap) > 1 or feedback.get(key(r), 0) >= 20
                else "possible",
                "available_in": sorted({x["host"] for x in r.get("locations", ())}),
                "source": r.get("source_label", "catalogue"),
                "saved_outcome": "accepted"
                if feedback.get(key(r), 0) > 0
                else "rejected"
                if feedback.get(key(r), 0) < 0
                else None,
                "stack": sorted(support),
                "related": sorted(hint),
                "summary": r["summary"][:190],
            }
            if parent != r:
                item["via"] = key(parent)
            if parent["type"] == "Account":
                item["access"] = "Claude account"
            if r.get("access"):
                item["access"] = r["access"]
            chosen.append({k: v for k, v in item.items() if v})
            if len(chosen) >= limit:
                break
        if chosen:
            out[cat] = chosen
    return out
