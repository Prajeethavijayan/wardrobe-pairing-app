from __future__ import annotations

import colorsys
from dataclasses import dataclass
from typing import Iterable


FIT_WEIGHTS = {
    "thin": {
        ("relaxed", "tight"): 28,
        ("relaxed", "fitted"): 26,
        ("relaxed", "relaxed"): 22,
        ("wide-leg", "fitted"): 24,
        ("straight", "structured"): 20,
        ("pleated", "fitted"): 20,
        ("fitted", "oversized"): 15,
        ("skinny", "fitted"): -18,
        ("tight", "tight"): -25,
        ("low-rise", "cropped"): -12,
    }
}

COLOR_NAMES = {
    "black": (20, 20, 20),
    "white": (245, 245, 245),
    "cream": (238, 225, 198),
    "gray": (130, 130, 130),
    "navy": (20, 35, 75),
    "blue": (55, 105, 180),
    "denim": (70, 105, 150),
    "green": (70, 125, 80),
    "olive": (100, 110, 55),
    "brown": (125, 80, 45),
    "tan": (190, 155, 105),
    "pink": (220, 120, 155),
    "red": (180, 45, 45),
    "maroon": (100, 25, 45),
    "purple": (115, 70, 145),
    "yellow": (215, 185, 65),
}


@dataclass(frozen=True)
class WardrobeItem:
    id: str
    name: str
    category: str
    fit: str
    length: str
    sleeve_length: str
    color_name: str
    rgb: tuple[int, int, int]
    image_path: str
    notes: str = ""


def closest_color_name(rgb: tuple[int, int, int]) -> str:
    def distance(candidate: tuple[int, int, int]) -> int:
        return sum((a - b) ** 2 for a, b in zip(rgb, candidate))

    return min(COLOR_NAMES, key=lambda name: distance(COLOR_NAMES[name]))


def rgb_to_hsv(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    r, g, b = [value / 255 for value in rgb]
    return colorsys.rgb_to_hsv(r, g, b)


def color_score(top: WardrobeItem, bottom: WardrobeItem) -> tuple[int, str]:
    top_h, top_s, top_v = rgb_to_hsv(top.rgb)
    bottom_h, bottom_s, bottom_v = rgb_to_hsv(bottom.rgb)
    hue_gap = abs(top_h - bottom_h)
    hue_gap = min(hue_gap, 1 - hue_gap)
    value_gap = abs(top_v - bottom_v)

    neutral_top = top_s < 0.18 or top.color_name in {"black", "white", "cream", "gray", "navy", "denim"}
    neutral_bottom = bottom_s < 0.18 or bottom.color_name in {"black", "white", "cream", "gray", "navy", "denim"}

    if neutral_top or neutral_bottom:
        score = 34 + int(value_gap * 16)
        return score, "easy neutral balance"
    if 0.04 <= hue_gap <= 0.12:
        return 32, "tonal color pairing"
    if 0.38 <= hue_gap <= 0.55:
        return 30, "soft complementary contrast"
    if value_gap > 0.35:
        return 26, "strong light/dark contrast"
    return 16, "low-contrast color match"


def fit_score(top: WardrobeItem, bottom: WardrobeItem, body_profile: str) -> tuple[int, str]:
    fit_map = FIT_WEIGHTS.get(body_profile, FIT_WEIGHTS["thin"])
    pair = (bottom.fit, top.fit)
    reverse_pair = (top.fit, bottom.fit)

    if pair in fit_map:
        score = fit_map[pair]
    elif reverse_pair in fit_map:
        score = fit_map[reverse_pair]
    else:
        score = 8

    if bottom.fit == "relaxed" and top.fit in {"tight", "fitted", "relaxed"}:
        reason = "matches your preferred cropped-top and relaxed-pant silhouette"
    elif bottom.fit in {"relaxed", "wide-leg", "straight", "pleated"} and top.fit in {"fitted", "structured", "regular", "tight"}:
        reason = "adds shape without swallowing your frame"
    elif top.fit in {"oversized", "relaxed"} and bottom.fit in {"straight", "fitted"}:
        reason = "keeps volume controlled"
    elif score < 0:
        reason = "may make the silhouette look too narrow"
    else:
        reason = "balanced proportions"
    return score, reason


def length_score(top: WardrobeItem, bottom: WardrobeItem) -> tuple[int, str]:
    if top.length == "cropped" and bottom.length == "full-length" and bottom.fit == "relaxed":
        return 16, "personal favorite: cropped top with full-length relaxed pants"
    if top.length == "cropped" and bottom.length == "full-length":
        return 12, "cropped top pairs well with a full-length bottom"
    if top.length == "cropped" and bottom.length in {"ankle", "full-length"}:
        return 8, "cropped top keeps the leg line clean"
    if top.length == "longline" and bottom.length == "ankle":
        return 5, "ankle-length bottom keeps a long top from feeling heavy"
    if top.length == "tunic" and bottom.fit in {"skinny", "straight", "fitted"}:
        return 6, "longer top balances with a slimmer bottom"
    if bottom.length == "cropped" and top.length in {"cropped", "short"}:
        return -4, "both pieces may shorten the visual line"
    if bottom.length == "ankle":
        return 4, "ankle-length bottom gives a neat break"
    return 2, "simple length balance"


def occasion_score(top: WardrobeItem, bottom: WardrobeItem, occasion: str) -> tuple[int, str]:
    text = f"{top.notes} {bottom.notes} {top.name} {bottom.name}".lower()
    if occasion == "casual":
        keywords = {"denim", "cotton", "tee", "t-shirt", "sweater", "cargo"}
    elif occasion == "work":
        keywords = {"trouser", "button", "shirt", "blouse", "structured", "pleated", "tailored"}
    else:
        keywords = {"silk", "satin", "black", "blouse", "wide-leg", "tailored", "dressy"}
    hits = sum(1 for keyword in keywords if keyword in text)
    return min(14, hits * 5), f"{occasion} cues"


def outfit_key(top: WardrobeItem, bottom: WardrobeItem) -> str:
    return f"{top.id}::{bottom.id}"


def style_keys(top: WardrobeItem, bottom: WardrobeItem) -> list[str]:
    return [
        f"top_fit:{top.fit}",
        f"top_length:{top.length}",
        f"top_sleeve:{top.sleeve_length}",
        f"top_color:{top.color_name}",
        f"bottom_category:{bottom.category}",
        f"bottom_fit:{bottom.fit}",
        f"bottom_length:{bottom.length}",
        f"bottom_color:{bottom.color_name}",
        f"silhouette:{top.length}:{top.fit}:{bottom.length}:{bottom.fit}",
        f"color_pair:{top.color_name}:{bottom.color_name}",
    ]


def average_rating(entry: dict) -> float:
    count = entry.get("count", 0)
    if not count:
        return 0
    return entry.get("score", 0) / count


def preference_score(top: WardrobeItem, bottom: WardrobeItem, feedback: dict | None) -> tuple[int, str | None]:
    if not feedback:
        return 0, None

    pair_entry = feedback.get("pairs", {}).get(outfit_key(top, bottom), {})
    pair_score = int(round(average_rating(pair_entry) * 10))

    style_total = 0
    for key in style_keys(top, bottom):
        style_entry = feedback.get("styles", {}).get(key, {})
        style_total += average_rating(style_entry)
    style_score = max(-18, min(18, int(round(style_total * 2))))

    total = pair_score + style_score
    if total > 0:
        return total, "boosted by your saved outfit ratings"
    if total < 0:
        return total, "lowered by your saved outfit ratings"
    return 0, None


def recommend_outfits(
    items: Iterable[WardrobeItem],
    body_profile: str = "thin",
    occasion: str = "casual",
    limit: int = 8,
    offset: int = 0,
    feedback: dict | None = None,
) -> list[dict]:
    tops = [item for item in items if item.category in {"top"}]
    bottoms = [item for item in items if item.category in {"bottom", "shorts", "skirt"}]
    recommendations = []

    for top in tops:
        for bottom in bottoms:
            c_score, c_reason = color_score(top, bottom)
            f_score, f_reason = fit_score(top, bottom, body_profile)
            l_score, l_reason = length_score(top, bottom)
            o_score, o_reason = occasion_score(top, bottom, occasion)
            p_score, p_reason = preference_score(top, bottom, feedback)
            reasons = [c_reason, f_reason, l_reason, o_reason]
            if p_reason:
                reasons.append(p_reason)
            total = max(0, c_score + f_score + l_score + o_score + p_score)
            recommendations.append(
                {
                    "score": total,
                    "top": top,
                    "bottom": bottom,
                    "reasons": reasons,
                }
            )

    ranked = sorted(recommendations, key=lambda row: row["score"], reverse=True)
    if not ranked:
        return []

    start = offset % len(ranked)
    end = start + limit
    if end <= len(ranked):
        return ranked[start:end]
    return ranked[start:] + ranked[: end - len(ranked)]
