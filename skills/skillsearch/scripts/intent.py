"""Offline concepts shared by library, workflow, observation and chat searches.

Each cue is an alternative. Within a cue, groups are ANDed, regardless of word order.
Terms describe behavior, so a third-party catalogue can participate without known IDs.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Concept:
    label: str
    lane: str
    terms: str
    cues: tuple
    check: str


def concept(label, lane, terms, cues, check):
    return Concept(
        label,
        lane,
        terms,
        tuple(
            tuple(re.compile(r"\b(?:" + part + r")\b") for part in cue.split(" & "))
            for cue in cues.split(" / ")
        ),
        check,
    )


SCROLL = r"scroll\w*|swip\w*|(?:page|content|text|sections?) (?:go\w*|mov\w*|slid\w*|pass\w*)|(?:go\w*|mov\w*|way) (?:down|up)|past (?:it|the)|(?:moves?|passes?|rolls?|goes|slides?) (?:by|past|underneath|beneath)|scrolltrigger"
FIXED = r"pin(?:ned|ning|s)?|stay\w*|stuck|stick\w*|freez\w*|fixed|hold\w*|still|stationary|lock\w*|in place|doesn.t move|doesn.t budge|don.t move|kept|without moving"
RULES = [
    concept(
        "pinned scrolling",
        "motion",
        "scrolltrigger pin scrub scroll sticky",
        FIXED
        + " & "
        + SCROLL
        + " / scrolltrigger|scroll trigger|pinned section|(?:headline|title|heading|header|sidebar|picture|photo|image|section) (?:sticks?|remains? fixed|stays? put|stays? still|stayed still|stays? in place)|(?:pin|sticky|pinned) (?:the |a |my )?(?:heading|header|headline|title|section|image|product|object|picture|card|panel|sidebar)",
        "Scroll both ways. Check pin, release, resize and reduced motion.",
    ),
    concept(
        "parallax",
        "motion",
        "parallax scroll depth scrolltrigger",
        "parallax / layers? & scroll\\w* / background|layers?|foreground|behind|pictures?|images?|photos?|panels?|objects? & slower|faster|different speeds?|different rates?|moves less|lags?|depth",
        "Compare foreground and background rates and check the static fallback.",
    ),
    concept(
        "pointer tracking",
        "motion",
        "cursor pointer mouse hover tracking interaction",
        "cursor|pointer|mouse|finger & follow\\w*|mov\\w*|track\\w*|trail\\w*|chase\\w*|tilt\\w*|react\\w*|lean\\w*|float\\w*|attached|moves? with|underneath / cursor trail|mouse move|magnetic buttons?",
        "Test pointer exit, touch and keyboard alternatives.",
    ),
    concept(
        "staggered type",
        "motion",
        "splittext stagger text animation typography",
        "letter by letter|word by word|typewriter|split ?text|one letter|one word|character by character / text|letters?|words?|headlines?|titles?|characters? & reveal\\w*|appear\\w*|stagger\\w*|fade\\w*|typ(?:e[ds]?|ing)|one at a time|one by one|in sequence|one after (?:another|the other)",
        "Check line breaks, accessible reading order and reduced motion.",
    ),
    concept(
        "exploded view",
        "3d",
        "exploded assembly disassembly 3d interaction",
        "explode[ds]?|exploded view|disassembl\\w*|cutaway / pieces?|parts?|layers?|object|model|product|lens|comes?|pull\\w*|take|came|break\\w* & apart|separat\\w*|spread out|back together",
        "Check alignment of the separated parts and their return to rest.",
    ),
    concept(
        "scroll control",
        "motion",
        "scrolltrigger scrub scroll gsap",
        SCROLL
        + " & scrub\\w*|separat\\w*|apart|explode\\w*|plays?|rotate\\w*|spin\\w*|reveal\\w*|model|animat\\w*|frame by frame|video",
        "Map both ends of scroll to the correct states and test reversing.",
    ),
    concept(
        "cinematic motion",
        "motion",
        "cinematic scroll motion animation timeline",
        "cinematic|like a (?:movie|film)|movie like|camera movement|film like",
        "Verify pacing and camera motion on a slower device.",
    ),
    concept(
        "reversible interaction",
        "motion",
        "animation reverse timing transition interaction",
        "interrupted|revers\\w*|bounce back|rapid taps?|quick taps?|smooth transition|ease in|double tap|hover effect",
        "Interrupt and reverse the interaction several times.",
    ),
    concept(
        "3D viewer",
        "3d",
        "threejs interaction orbit rotate 3d webgl",
        "spin\\w*|rotat\\w*|drag\\w*|turn\\w*|orbit\\w* & around|item|360|object|model|shoe|product|3d|viewer / 3d viewer|360 view|webgl|three js",
        "Check rotation limits, camera reset and touch.",
    ),
    concept(
        "surface finish",
        "3d",
        "materials threejs glass metal physical reflection",
        "metallic|chrome|glossy|frosted glass|reflections?|realistic materials?|shiny|brushed metal",
        "Inspect highlights, reflections and readability under different light.",
    ),
    concept(
        "scene lighting",
        "3d",
        "threejs lighting lights shadows",
        "lighting|cast shadows?|soft shadows?|rim light|studio lights?|illuminate\\w*",
        "Check exposure and shadows across the scene.",
    ),
    concept(
        "animation performance",
        "motion",
        "gsap performance animation optimize smooth",
        "lag\\w*|jerky|choppy|jitter\\w*|stutter\\w*|slow|drops? frames|jank\\w* & animation\\w*|scroll\\w*|motion|transition\\w*",
        "Compare frame times before and after on mobile.",
    ),
    concept(
        "page speed",
        "dev",
        "web performance optimize loading vitals",
        "pag(?:e|es)|load\\w*|site|open|opening|website|app|images?|lighthouse & slow\\w*|forever|fast\\w*|(?:tak(?:e|es|ing)|took) (?:too |so |a )?long|speed|heavy|wait\\w*|ages|long time|instant\\w* / web vitals|page speed|large images|slow loading|loading time|load time",
        "Compare actual request sizes, render timing and layout shifts.",
    ),
    concept(
        "form persistence",
        "dev",
        "form state persistence regression debug checkout",
        "checkout|forms?|fields?|basket|cart|typed|filled in|entered|inputs? & lost|los\\w*|forget\\w*|forgot|reset\\w*|clear\\w*|empty|disappear\\w*|vanish\\w*|gone|eras\\w*|keep\\w*|save[ds]?|remember\\w*|wip\\w*",
        "Reproduce navigation and refresh. Verify retained non-sensitive fields.",
    ),
    concept(
        "debugging",
        "dev",
        "regression debug fix test error",
        "keeps? (?:breaking|crashing|freezing)|stopped working|nothing happens|can.t click|won.t open|something broke|doesn.t work|blank screen|goes blank|broken button|buttons? (?:do|does) nothing|find the bug|keeps? failing",
        "Capture a failing example. Reproduce it before editing and verify nearby cases afterward.",
    ),
    concept(
        "accessible interface",
        "design",
        "accessibility keyboard accessible contrast focus",
        "screen reader|color contrast|colour contrast|hard to see|low contrast|keyboard only|without (?:a |the )?mouse|without seeing|using (?:the )?keyboard|tab key|accessible|accessibility",
        "Verify focus order, text contrast, zoom and accessible names.",
    ),
    concept(
        "publishing",
        "dev",
        "deploy deployment hosting publish",
        "put (?:it|this|(?:the |my |our |this )?(?:site|app|website|page|project)) online|go live|make (?:it|this|the site) live|publish (?:my|this|the) (?:site|website|app)|take (?:it|this|the site) live",
        "Check build output, target environment and release permission before publishing.",
    ),
    concept(
        "search visibility",
        "marketing",
        "seo ranking organic search",
        "show up (?:on|in) (?:google|search)|rank higher|find (?:my|our|the) (?:site|website|business) on google|seo|search engines?|google results|organic traffic",
        "Verify titles, indexing settings, canonical links and relevant landing page copy.",
    ),
    concept(
        "brand mark",
        "design",
        "logo brand mark identity",
        "logo|wordmark|monogram|brand mark|company symbol",
        "Check small sizes, monochrome contrast and recognizability.",
    ),
    concept(
        "browser testing",
        "dev",
        "playwright browser test",
        "playwright|browser test\\w*|end to end|test in chrome / check|test\\w*|verify & browser|desktop|mobile|phone|buttons?|breakpoints?",
        "Exercise the changed flow on narrow and wide screens.",
    ),
    concept(
        "layout and hierarchy",
        "design",
        "layout spacing typography hierarchy responsive design",
        "cleaner|clean up the look|(?:looks?|feels?|seems?|is) (?:really |too |so |very |a bit )?(?:dated|boring|plain|basic|empty|lifeless|messy|cheap|generic|off)|empty space|uneven gaps?|space between|clutter\\w*|cramp\\w*|crowded|padding|spacing|typography|misalign\\w*|looks? (?:cheap|generic|messy|off)|margins?|visual hierarchy|text overlaps?|too busy|more breathing room|line up|layout|hard to read|white space|whitespace / mobile|small screen|phone & overflow\\w*|cut off|fit|outside|broken|breaks|sideways",
        "Check alignment, wrapping, zoom and phone width.",
    ),
    concept(
        "brand direction",
        "design",
        "brand identity design typography",
        "brand identity|visual identity|match (?:our|my|the) brand|brand guidelines|brand colors?|luxury|premium|high end",
        "Compare spacing, type and colors with the brand references.",
    ),
    concept(
        "captions",
        "video",
        "captions subtitle video timing",
        "captions?|subtitles?|srt / speech|talk\\w*|speak\\w*|audio|voice & text|words|read|on screen|bottom",
        "Check words, sync, line breaks and safe areas at playback speed.",
    ),
    concept(
        "video production",
        "video",
        "video composition render reel remotion",
        "reels?|tiktok|promo video|short film|launch film|export video|video edit\\w*|video production|vertical video|social video|make a video",
        "Check duration, dimensions, sound and the final frame.",
    ),
    concept(
        "conversion copy",
        "marketing",
        "copywriting conversion positioning marketing",
        "copywriting|headline copy|call to action|conversions?|more sales|sell more|sign ups?|signups?|landing page copy|more clicks|buy more|more people to buy / visitors?|customers?|people & buy\\w*|purchase\\w*|click\\w*|sign up|subscri\\w*|convert\\w*",
        "Check the offer, supporting evidence and primary action.",
    ),
    concept(
        "launch campaign",
        "marketing",
        "marketing campaign launch positioning",
        "launch campaign|campaign\\w*|go to market|launch plan|social posts?|promot\\w*|market our|bringing in leads|reach more|more leads|announce\\w*",
        "Check audience, channels and how to measure the intended response.",
    ),
    concept(
        "pricing",
        "marketing",
        "pricing offer strategy",
        "pricing|how much (?:to|should)|set (?:a |the )?price|what to charge|price tiers",
        "Check audience, constraints and assumptions behind pricing.",
    ),
]


def concepts(text):
    clean = re.sub(r"[^\w']+", " ", text[:8000].casefold()).strip()
    return [c for c in RULES if any(all(p.search(clean) for p in cue) for cue in c.cues)]


def enrich(text):
    return {t for c in concepts(text) for t in c.terms.split()}


def affinity(concepts_found, title, terms, tags):
    """Give specific terms in names more weight than generic words in descriptions."""
    best = 0
    match = []
    for c in concepts_found:
        terms_in_order = c.terms.split()
        anchor = terms_in_order[0]
        common = set(terms_in_order) & terms
        if not common:
            continue
        strong = anchor in title or len(common) >= 2 or (anchor in terms and c.lane in tags)
        if not strong:
            continue
        score = 23 if anchor in title else 17 if anchor in terms else 0
        score += 4 * len(common) + 5 * len(title & common) + (7 if c.lane in tags else 0)
        if c.lane not in tags:
            score *= 0.55
        best = max(best, score)
        match.append(c.label)
    return best, match


# Short catalogues often omit the specific operations that a tool supports.
# These terms supplement metadata only if a matching package actually exists.
OPERATIONS = {
    "motion-design": "pointer cursor tracking timing transition interaction",
    "gsap-core": "tween stagger pointer cursor hover animation",
    "gsap-plugins": "splittext plugin text draggable",
    "gsap-scrolltrigger": "parallax scrolltrigger scrub pin sticky scroll",
    "gsap-performance": "optimize smooth performance animation",
    "gsap-timeline": "sequence reverse timing transition",
    "threejs-interaction": "orbit rotate pointer interactive viewer",
    "threejs-animation": "assembly exploded disassembly animation",
    "threejs-materials": "glass metal physical reflection",
    "cinematic-scroll-websites": "cinematic scroll motion reveal",
    "web-perf": "loading optimize performance vitals",
    "impeccable": "typography interface layout spacing design responsive",
    "taste-copywriting": "copywriting conversion copy",
    "remotion-captions": "captions subtitles timing",
    "regression-trace": "state regression debug reproduce bug fix",
    "taste-brand-mark": "logo brand mark identity",
    "founder-seo": "seo ranking search organic",
    "interaction-timing": "scroll sticky timing transition interaction reverse stagger",
    "inertia-rails-forms": "form state persistence regression",
    "founder-marketing": "marketing campaign",
    "founder-pricing": "pricing strategy offer",
}
