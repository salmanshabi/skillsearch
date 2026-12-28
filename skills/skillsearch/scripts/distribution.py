"""Versioned installation manifest shared by the installer and diagnostics."""

VERSION = "2.1.0"
NAMES = ["skillsearch"] + [
    "skillsearch-" + s
    for s in (
        "design",
        "dev",
        "motion",
        "3d",
        "video",
        "marketing",
        "recall",
        "visual",
        "audit",
        "stack",
        "save",
        "create",
        "memory",
        "doctor",
    )
]
CORE = ["references/starter.json", "references/workflows.md", "references/tools.md"] + [
    "scripts/" + m + ".py"
    for m in (
        "catalogue",
        "history",
        "lanes",
        "library_next",
        "materialize",
        "rank",
        "skillsearch",
        "intent",
        "memory",
        "discovery",
        "review",
        "planner",
        "author",
        "distribution",
    )
]
