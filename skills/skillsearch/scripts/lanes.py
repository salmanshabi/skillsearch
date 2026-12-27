"""Category membership is inferred from NEXT metadata, including future entries."""

import re

DEFAULTS = {
    "design": "interface typography layout impeccable",
    "dev": "feature development review testing",
    "motion": "motion animation timeline scroll",
    "3d": "threejs 3d scene interaction lighting",
    "video": "video render remotion hyperframes",
    "marketing": "marketing positioning brand copywriting",
}


def categories(row):
    if row.get("categories"):
        return set(row["categories"])
    kind, topic = row["type"], row.get("topic", "").lower()
    family = row.get("family", "").lower()
    slug = row.get("slug", "")
    title = row["title"].lower()
    if kind == "Skill":
        tags = set(
            {
                "design": ["design"],
                "motion": ["motion"],
                "3d": ["3d"],
                "video": ["video"],
                "workflow": ["dev"],
                "business": ["marketing"],
                "writing": ["marketing"],
            }.get(topic, ())
        )
        if slug in ("threejs-animation", "shadergradient", "threejs-interaction", "threejs-physics"):
            tags.add("motion")
        if slug in (
            "cinematic-scroll-websites",
            "walk-in",
            "motionsites-web-builder",
            "motion-design",
            "founder-brand",
            "taste-copywriting",
        ):
            tags.add("design")
        if slug.startswith("shadcn-") or slug in ("21st-sdk", "ui-ux-pro-max", "web-perf"):
            tags.update(("dev", "design"))
        if slug in ("motion-design", "motion-design-archive", "motion-design-lottie", "gsap-timeline"):
            tags.add("video")
        if slug in ("walk-in", "cinematic-scroll-websites"):
            tags.add("3d")
        if tags:
            return tags
    elif kind == "Prompt":
        tags = {"motion", "design"}
        if topic == "brand":
            tags.add("marketing")
        if topic == "interface":
            tags.add("dev")
        brief = " ".join(
            row.get(k, "") for k in ("method", "summary", "cue", "artBrief", "prompt", "interaction")
        ).lower()
        if re.search(
            r"\b(3d|webgl2?|three\.?js|r3f|glsl|mesh|shader|raymarch\w*|webgpu|perspectivecamera|indexed triangles|depth buffer|vertices)\b",
            brief,
        ):
            tags.add("3d")
        if re.search(
            r"\b(video (?:edit|reel|player)|storyboard|showreel|film studio|remotion|hyperframes)\b",
            brief,
        ):
            tags.add("video")
        return tags
    elif kind in ("Plugin", "Included skill", "Command", "Agent"):
        parent = title if kind == "Plugin" else family
        if parent == "figma":
            tags = {"design"}
            if any(w in title for w in ("motion", "shader", "3d")):
                tags.add("motion")
            if any(w in title for w in ("shader", "3d")):
                tags.add("3d")
            if "code" in title:
                tags.add("dev")
            return tags
        if parent in ("frontend-design", "playground"):
            return {"design", "dev"}
        if parent == "marketing":
            return {"marketing"}
        if parent == "posthog" and any(
            w in title
            for w in (
                "campaign",
                "marketing",
                "conversion",
                "funnel",
                "attribution",
                "retention",
                "growth",
            )
        ):
            return {"marketing", "dev"}
        if parent == "vercel" and any(
            w in title for w in ("design", "interface", "accessibility", "v0")
        ):
            return {"dev", "design"}
        if "video" in title:
            return {"dev", "video"}
        if parent != "anthropic-skills":
            return {"dev"}
    text = " ".join((title, topic, family, row.get("summary", ""))).lower()
    patterns = {
        "design": r"design|typography|\bui\b|figma|layout|portfolio|illustration|font",
        "dev": r"developer|workflow|testing|repository|coding|debug|deploy|frontend|backend|framework",
        "motion": r"motion|animat|gsap|scroll|lottie|interaction",
        "3d": r"3d|three\.?js|webgl|shader|spline|glsl",
        "video": r"video|remotion|hyperframes|editing|footage|captions",
        "marketing": r"marketing|branding|launch|copywriting|business|\bseo\b|sales|campaign",
    }
    return {name for name, pattern in patterns.items() if re.search(pattern, text)}
