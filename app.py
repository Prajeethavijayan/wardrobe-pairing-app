from __future__ import annotations

import json
import re
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pandas as pd
import streamlit as st

from image_utils import dominant_rgb, save_upload
from style_rules import WardrobeItem, closest_color_name, outfit_key, recommend_outfits, style_keys


APP_DIR = Path(__file__).parent
DATA_DIR = APP_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
CATALOG_PATH = DATA_DIR / "wardrobe.json"
FEEDBACK_PATH = DATA_DIR / "feedback.json"

CATEGORIES = ["top", "bottom", "shorts", "skirt", "jacket", "dress", "shoes", "accessory"]
TOP_CATEGORIES = {"top"}
BOTTOM_CATEGORIES = {"bottom", "shorts", "skirt"}
OUTERWEAR_CATEGORIES = {"jacket"}
EXTRA_CATEGORIES = {"dress", "shoes", "accessory"}
FITS = ["fitted", "structured", "relaxed", "oversized", "straight", "wide-leg", "pleated", "skinny", "tight", "regular"]
LENGTHS = ["regular", "cropped", "short", "hip-length", "longline", "tunic", "ankle", "full-length"]
SLEEVE_LENGTHS = ["not applicable", "sleeveless", "cap sleeve", "short sleeve", "half sleeve", "three-quarter sleeve", "long sleeve"]
OCCASIONS = ["casual", "work", "evening"]
PLANNER_CATEGORY_ALIASES = {
    "top": "top",
    "tops": "top",
    "shirt": "top",
    "shirts": "top",
    "tee": "top",
    "tees": "top",
    "bottom": "bottom",
    "bottoms": "bottom",
    "pant": "bottom",
    "pants": "bottom",
    "jean": "bottom",
    "jeans": "bottom",
    "trouser": "bottom",
    "trousers": "bottom",
    "short": "shorts",
    "shorts": "shorts",
    "skirt": "skirt",
    "skirts": "skirt",
    "jacket": "jacket",
    "jackets": "jacket",
    "blazer": "jacket",
    "blazers": "jacket",
    "cardigan": "jacket",
    "cardigans": "jacket",
    "dress": "dress",
    "dresses": "dress",
    "shoe": "shoes",
    "shoes": "shoes",
    "accessory": "accessory",
    "accessories": "accessory",
}


def file_hash(path: str | Path) -> str | None:
    path = Path(path)
    if not path.exists():
        return None
    return sha256(path.read_bytes()).hexdigest()


def load_catalog() -> list[dict]:
    if not CATALOG_PATH.exists():
        return []
    return json.loads(CATALOG_PATH.read_text())


def save_catalog(items: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CATALOG_PATH.write_text(json.dumps(items, indent=2))


def load_feedback() -> dict:
    if not FEEDBACK_PATH.exists():
        return {"pairs": {}, "styles": {}}
    feedback = json.loads(FEEDBACK_PATH.read_text())
    feedback.setdefault("pairs", {})
    feedback.setdefault("styles", {})
    return feedback


def save_feedback(feedback: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    FEEDBACK_PATH.write_text(json.dumps(feedback, indent=2))


def add_rating(entry: dict, value: int) -> None:
    entry["score"] = entry.get("score", 0) + value
    entry["count"] = entry.get("count", 0) + 1


def rate_outfit(top: WardrobeItem, bottom: WardrobeItem, value: int) -> None:
    feedback = load_feedback()
    pair_key = outfit_key(top, bottom)
    add_rating(feedback["pairs"].setdefault(pair_key, {}), value)
    for style_key in style_keys(top, bottom):
        add_rating(feedback["styles"].setdefault(style_key, {}), value)
    feedback["updated_at"] = datetime.now().isoformat(timespec="seconds")
    save_feedback(feedback)


def pair_rating_value(feedback: dict, top: WardrobeItem, bottom: WardrobeItem) -> float:
    entry = feedback.get("pairs", {}).get(outfit_key(top, bottom), {})
    count = entry.get("count", 0)
    if not count:
        return 0
    return entry.get("score", 0) / count


def pair_rating_label(value: float) -> str | None:
    if value >= 1.5:
        return "Love"
    if value > 0:
        return "Like"
    if value < 0:
        return "Not for me"
    return None


def add_missing_hashes(items: list[dict]) -> bool:
    changed = False
    for row in items:
        if not row.get("file_hash"):
            digest = file_hash(row["image_path"])
            if digest:
                row["file_hash"] = digest
                changed = True
    return changed


def as_item(row: dict) -> WardrobeItem:
    length = row.get("length", "cropped" if row.get("fit") == "cropped" else "regular")
    fit = "regular" if row.get("fit") == "cropped" else row["fit"]
    sleeve_length = row.get("sleeve_length", "not applicable")
    return WardrobeItem(
        id=row["id"],
        name=row["name"],
        category=row["category"],
        fit=fit,
        length=length,
        sleeve_length=sleeve_length,
        color_name=row["color_name"],
        rgb=tuple(row["rgb"]),
        image_path=row["image_path"],
        notes=row.get("notes", ""),
    )


def add_items(uploaded_files, defaults: dict) -> tuple[list[dict], list[str]]:
    catalog = load_catalog()
    if add_missing_hashes(catalog):
        save_catalog(catalog)
    existing_hashes = {row["file_hash"] for row in catalog if row.get("file_hash")}
    added = []
    skipped = []
    for uploaded_file in uploaded_files:
        saved_path = save_upload(uploaded_file, UPLOAD_DIR)
        digest = file_hash(saved_path)
        if digest in existing_hashes:
            saved_path.unlink(missing_ok=True)
            skipped.append(uploaded_file.name)
            continue

        rgb = dominant_rgb(saved_path)
        item = {
            "id": uuid4().hex,
            "name": Path(uploaded_file.name).stem.replace("_", " ").title(),
            "category": defaults["category"],
            "fit": defaults["fit"],
            "length": defaults["length"],
            "sleeve_length": defaults["sleeve_length"],
            "color_name": closest_color_name(rgb),
            "rgb": list(rgb),
            "image_path": str(saved_path),
            "notes": defaults["notes"],
            "source_name": uploaded_file.name,
            "file_hash": digest,
            "added_at": datetime.now().isoformat(timespec="seconds"),
        }
        catalog.append(item)
        added.append(item)
        if digest:
            existing_hashes.add(digest)
    save_catalog(catalog)
    return added, skipped


def update_item(item_id: str, field: str, value) -> None:
    catalog = load_catalog()
    for row in catalog:
        if row["id"] == item_id:
            row[field] = value
            break
    save_catalog(catalog)


def delete_item(item_id: str) -> None:
    catalog = load_catalog()
    removed_paths = [row["image_path"] for row in catalog if row["id"] == item_id]
    catalog = [row for row in catalog if row["id"] != item_id]
    save_catalog(catalog)
    remaining_paths = {row["image_path"] for row in catalog}
    for image_path in removed_paths:
        if image_path not in remaining_paths:
            Path(image_path).unlink(missing_ok=True)


def remove_duplicates() -> tuple[int, int]:
    catalog = load_catalog()
    cleaned = []
    seen_hashes = set()
    removed_items = 0
    removed_files = 0

    for row in catalog:
        digest = row.get("file_hash") or file_hash(row["image_path"])
        if digest:
            row["file_hash"] = digest
        if digest and digest in seen_hashes:
            removed_items += 1
            image_path = Path(row["image_path"])
            if image_path.exists():
                image_path.unlink()
                removed_files += 1
            continue

        if digest:
            seen_hashes.add(digest)
        cleaned.append(row)

    if len(cleaned) != len(catalog) or add_missing_hashes(cleaned):
        save_catalog(cleaned)
    return removed_items, removed_files


def remove_orphan_uploads() -> int:
    catalog_paths = {Path(row["image_path"]) for row in load_catalog()}
    removed = 0
    if not UPLOAD_DIR.exists():
        return removed
    for image_path in UPLOAD_DIR.iterdir():
        if image_path.is_file() and image_path not in catalog_paths:
            image_path.unlink()
            removed += 1
    return removed


def parse_trip_prompt(prompt: str) -> tuple[int, dict[str, int], str]:
    text = prompt.lower()
    days = 3
    day_match = re.search(r"(\d+)\s*(?:day|days)", text)
    if day_match:
        days = max(1, min(14, int(day_match.group(1))))

    requested: dict[str, int] = {}
    for count, word in re.findall(r"(\d+)\s+([a-z-]+)", text):
        category = PLANNER_CATEGORY_ALIASES.get(word.rstrip(".,"))
        if category:
            requested[category] = requested.get(category, 0) + int(count)

    if "few more tops" in text or "extra tops" in text:
        requested["top"] = max(requested.get("top", 0), days + 1)
    if "few more bottoms" in text or "extra bottoms" in text:
        requested["bottom"] = max(requested.get("bottom", 0), max(1, days - 1))

    requested.setdefault("top", days)
    requested.setdefault("bottom", min(days, 2))
    if "jacket" in text or "outerwear" in text:
        requested.setdefault("jacket", 1)

    occasion = "vacation" if "vacation" in text or "trip" in text else "casual"
    return days, requested, occasion


def category_matches(item: WardrobeItem, category: str) -> bool:
    if category == "bottom":
        return item.category in BOTTOM_CATEGORIES
    if category == "top":
        return item.category in TOP_CATEGORIES
    if category == "jacket":
        return item.category in OUTERWEAR_CATEGORIES
    return item.category == category


def select_items_for_category(items: list[WardrobeItem], category: str, count: int) -> list[WardrobeItem]:
    matches = [item for item in items if category_matches(item, category)]
    if not matches:
        return []
    ordered = sorted(
        matches,
        key=lambda item: (
            item.category != category,
            item.color_name not in {"black", "white", "cream", "gray", "navy", "denim"},
            item.name,
        ),
    )
    return ordered[:count]


def build_trip_plan(items: list[WardrobeItem], prompt: str) -> dict:
    days, requested, occasion = parse_trip_prompt(prompt)
    packing_list = {
        category: select_items_for_category(items, category, count)
        for category, count in requested.items()
    }
    missing = {
        category: count - len(selected)
        for category, count in requested.items()
        for selected in [packing_list[category]]
        if len(selected) < count
    }

    tops = packing_list.get("top", [])
    bottoms = (
        packing_list.get("shorts", [])
        + packing_list.get("skirt", [])
        + packing_list.get("bottom", [])
    )
    jackets = packing_list.get("jacket", [])
    outfits = []

    for day in range(days):
        top = tops[day % len(tops)] if tops else None
        bottom = bottoms[day % len(bottoms)] if bottoms else None
        jacket = jackets[day % len(jackets)] if jackets and (day == 0 or day % 2 == 1) else None
        outfits.append({"day": day + 1, "top": top, "bottom": bottom, "jacket": jacket})

    return {
        "days": days,
        "occasion": occasion,
        "requested": requested,
        "packing_list": packing_list,
        "missing": missing,
        "outfits": outfits,
    }


st.set_page_config(page_title="Wardrobe Pairing Studio", page_icon="shirt", layout="wide")

st.markdown(
    """
    <style>
    .stApp,
    .stApp *,
    section[data-testid="stSidebar"],
    section[data-testid="stSidebar"] *,
    [data-testid="stMarkdownContainer"],
    [data-testid="stMarkdownContainer"] *,
    [data-testid="stCaptionContainer"],
    [data-testid="stWidgetLabel"],
    [data-testid="stWidgetLabel"] *,
    [data-testid="stMetric"],
    [data-testid="stMetric"] *,
    [data-testid="stDataFrame"],
    [data-testid="stDataFrame"] * {
        color: #111111 !important;
    }
    .stApp { background: #faf9f6; }
    section[data-testid="stSidebar"] { background: #f1efe8; }
    div[data-testid="stMetric"] { background: #ffffff; border: 1px solid #ddd8cb; padding: 12px; border-radius: 8px; }
    .item-card { border: 1px solid #ddd8cb; border-radius: 8px; padding: 12px; background: #fff; }
    .score { font-size: 1.35rem; font-weight: 700; }
    button,
    button *,
    input,
    textarea,
    select,
    [role="button"],
    [role="button"] *,
    [role="tab"],
    [role="tab"] *,
    [role="option"],
    [role="option"] *,
    [data-baseweb="select"] *,
    [data-baseweb="input"] *,
    [data-baseweb="textarea"] *,
    [data-baseweb="radio"] *,
    [data-baseweb="tab"] * {
        color: #111111 !important;
    }
    input,
    textarea,
    [data-baseweb="select"] > div,
    [data-baseweb="input"] > div,
    [data-baseweb="textarea"] > div {
        background-color: #ffffff !important;
    }
    [data-testid="stFileUploaderDropzone"],
    [data-testid="stFileUploaderDropzone"] *,
    [data-testid="stFileUploader"] section,
    [data-testid="stFileUploader"] section *,
    [data-testid="stFileUploader"] button,
    [data-testid="stFileUploader"] button * {
        background-color: #ffffff !important;
        color: #111111 !important;
        border-color: #ddd8cb !important;
    }
    [data-testid="stFileUploaderDropzone"] {
        border: 1px solid #ddd8cb !important;
        border-radius: 8px !important;
    }
    [data-baseweb="segmented-control"],
    [data-baseweb="segmented-control"] *,
    [data-testid="stSegmentedControl"],
    [data-testid="stSegmentedControl"] * {
        color: #111111 !important;
    }
    [data-baseweb="segmented-control"] button,
    [data-testid="stSegmentedControl"] button {
        background-color: #ffffff !important;
        border-color: #ddd8cb !important;
    }
    [data-baseweb="segmented-control"] button[aria-checked="true"],
    [data-testid="stSegmentedControl"] button[aria-checked="true"] {
        background-color: #fff4ef !important;
        border-color: #ff4b4b !important;
    }
    [data-baseweb="popover"],
    [data-baseweb="popover"] *,
    [data-baseweb="menu"],
    [data-baseweb="menu"] *,
    [role="listbox"],
    [role="listbox"] *,
    [role="menu"],
    [role="menu"] *,
    [role="option"],
    [role="option"] * {
        background-color: #ffffff !important;
        color: #111111 !important;
    }
    [role="option"]:hover,
    [role="option"]:hover *,
    [aria-selected="true"],
    [aria-selected="true"] * {
        background-color: #ece8dc !important;
        color: #111111 !important;
    }
    div[data-testid="stButton"] button,
    div[data-testid="stButton"] button *,
    button[kind],
    button[kind] *,
    button[data-testid^="baseButton"],
    button[data-testid^="baseButton"] *,
    [data-testid="stSegmentedControl"] label,
    [data-testid="stSegmentedControl"] label *,
    [data-testid="stSegmentedControl"] [role="radiogroup"],
    [data-testid="stSegmentedControl"] [role="radiogroup"] *,
    [data-baseweb="segmented-control"] label,
    [data-baseweb="segmented-control"] label * {
        background-color: #ffffff !important;
        color: #111111 !important;
        border-color: #ddd8cb !important;
        opacity: 1 !important;
    }
    div[data-testid="stButton"] button:hover,
    button[kind]:hover,
    button[data-testid^="baseButton"]:hover,
    [data-testid="stSegmentedControl"] label:hover,
    [data-baseweb="segmented-control"] label:hover {
        background-color: #f6f1e8 !important;
        color: #111111 !important;
        border-color: #cfc7b7 !important;
    }
    [data-testid="stSegmentedControl"] label:has(input:checked),
    [data-testid="stSegmentedControl"] [aria-checked="true"],
    [data-testid="stSegmentedControl"] [aria-selected="true"],
    [data-baseweb="segmented-control"] [aria-checked="true"],
    [data-baseweb="segmented-control"] [aria-selected="true"] {
        background-color: #fff4ef !important;
        color: #111111 !important;
        border-color: #ff4b4b !important;
    }
    div[data-testid="stButton"] button[kind="primary"],
    div[data-testid="stButton"] button[kind="primary"] *,
    button[kind="primary"],
    button[kind="primary"] *,
    button[data-testid="baseButton-primary"],
    button[data-testid="baseButton-primary"] * {
        background-color: #ff4b4b !important;
        color: #ffffff !important;
        border-color: #d73333 !important;
    }
    div[data-testid="stButton"] button[kind="primary"]:hover,
    button[kind="primary"]:hover,
    button[data-testid="baseButton-primary"]:hover {
        background-color: #d73333 !important;
        color: #ffffff !important;
        border-color: #b92525 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Wardrobe Pairing Studio")
st.caption("Upload your tops and pants, refine their fit/color tags, then get outfit ideas tuned for a slim frame.")

with st.sidebar:
    st.header("Add clothes")
    if st.session_state.get("cleanup_message"):
        st.success(st.session_state.pop("cleanup_message"))

    uploaded = st.file_uploader("Photos", type=["jpg", "jpeg", "png", "webp", "heic", "heif"], accept_multiple_files=True)
    if uploaded:
        st.caption(f"{len(uploaded)} photo(s) selected")
        for uploaded_file in uploaded:
            st.write(f"- {uploaded_file.name}")
    default_category = st.selectbox("Item type for selected photos", CATEGORIES, index=0)
    default_fit = st.selectbox("Default fit", FITS, index=0)
    default_length = st.selectbox("Default length", LENGTHS, index=0)
    default_sleeve_length = st.selectbox("Default sleeve length", SLEEVE_LENGTHS, index=0)
    default_notes = st.text_area("Notes for this upload batch", placeholder="Example: cotton tee, high waist, office, summer")
    if st.button("Add selected photos to wardrobe", type="primary", disabled=not uploaded):
        try:
            added_items, skipped_files = add_items(
                uploaded,
                {
                    "category": default_category,
                    "fit": default_fit,
                    "length": default_length,
                    "sleeve_length": default_sleeve_length,
                    "notes": default_notes,
                },
            )
        except Exception as error:
            st.error(f"Upload failed: {error}")
        else:
            st.session_state["last_added"] = added_items
            message = f"Added {len(added_items)} item(s)."
            if skipped_files:
                message += f" Skipped {len(skipped_files)} duplicate(s)."
            st.success(message)

    st.divider()
    if st.button("Remove duplicate files"):
        duplicate_items, duplicate_files = remove_duplicates()
        orphan_files = remove_orphan_uploads()
        st.session_state["cleanup_message"] = (
            f"Removed {duplicate_items} duplicate catalog item(s), "
            f"{duplicate_files} duplicate file(s), and {orphan_files} unused upload file(s)."
        )
        st.rerun()

catalog_rows = load_catalog()
items = [as_item(row) for row in catalog_rows]
tops = [item for item in items if item.category in TOP_CATEGORIES]
bottoms = [item for item in items if item.category in BOTTOM_CATEGORIES]
jackets = [item for item in items if item.category in OUTERWEAR_CATEGORIES]

summary_a, summary_b, summary_c, summary_d = st.columns(4)
summary_a.metric("Tops", len(tops))
summary_b.metric("Bottoms", len(bottoms))
summary_c.metric("Jackets", len(jackets))
summary_d.metric("Possible outfits", len(tops) * len(bottoms))

if st.session_state.get("last_added"):
    st.success(f"Added {len(st.session_state['last_added'])} new item(s) to your wardrobe.")
    preview_cols = st.columns(min(4, len(st.session_state["last_added"])))
    for index, row in enumerate(st.session_state["last_added"][:4]):
        with preview_cols[index % len(preview_cols)]:
            st.image(row["image_path"], caption=f"{row['name']} · {row['category']} · {row.get('length', 'regular')}", width="stretch")

tabs = st.tabs(["Outfits", "Trip Planner", "Wardrobe"])

with tabs[0]:
    left, right = st.columns([1, 3])
    with left:
        occasion = st.selectbox("Occasion", OCCASIONS)
        limit = st.slider("Suggestions", 3, 20, 8)
        generate_outfits = st.button("Go", type="primary")

        if generate_outfits:
            st.session_state["outfit_preferences"] = {
                "occasion": occasion,
                "limit": limit,
                "offset": 0,
            }

    if not tops or not bottoms:
        if tops and not bottoms:
            st.info("You have tops saved, but no pants/bottoms yet. Choose 'bottom' before adding pants, or open the Wardrobe tab and change existing pants from top to bottom.")
        elif bottoms and not tops:
            st.info("You have bottoms saved, but no tops yet. Choose 'top' before adding tops, or open the Wardrobe tab and change existing tops from bottom to top.")
        else:
            st.info("Add at least one top and one bottom to start generating outfit suggestions.")
    elif not st.session_state.get("outfit_preferences"):
        st.info("Choose your outfit preferences, then click Go.")
    else:
        outfit_preferences = st.session_state["outfit_preferences"]
        feedback = load_feedback()
        refresh_cols = st.columns([1, 4])
        with refresh_cols[0]:
            if st.button("Refresh"):
                outfit_preferences["offset"] = outfit_preferences.get("offset", 0) + outfit_preferences["limit"]
                st.session_state["outfit_preferences"] = outfit_preferences
                st.rerun()

        recommendations = recommend_outfits(
            items,
            body_profile="thin",
            occasion=outfit_preferences["occasion"],
            limit=outfit_preferences["limit"],
            offset=outfit_preferences.get("offset", 0),
            feedback=feedback,
        )
        for index, rec in enumerate(recommendations):
            top = rec["top"]
            bottom = rec["bottom"]
            top_sleeve_text = f" · {top.sleeve_length}" if top.sleeve_length != "not applicable" else ""
            cols = st.columns([1.1, 1.1, 2])
            with cols[0]:
                st.image(top.image_path, caption=f"{top.name} · {top.fit} · {top.length}{top_sleeve_text} · {top.color_name}", width="stretch")
            with cols[1]:
                st.image(bottom.image_path, caption=f"{bottom.name} · {bottom.fit} · {bottom.length} · {bottom.color_name}", width="stretch")
            with cols[2]:
                st.markdown(f"<div class='score'>{rec['score']} / 100</div>", unsafe_allow_html=True)
                st.write("Why it works:")
                for reason in rec["reasons"]:
                    st.write(f"- {reason}")
                st.write("Styling note: your preferred cropped top with full-length relaxed pants gets a boost, because it balances a clean waistline with easy volume.")
                current_rating = pair_rating_label(pair_rating_value(feedback, top, bottom))
                if current_rating:
                    st.caption(f"Your rating: {current_rating}")
                rating_cols = st.columns(3)
                rating_key = f"{top.id}-{bottom.id}-{outfit_preferences.get('offset', 0)}-{index}"
                if rating_cols[0].button("Love", key=f"love-{rating_key}", type="primary" if current_rating == "Love" else "secondary"):
                    rate_outfit(top, bottom, 2)
                    st.success("Saved. Similar outfits will rank higher.")
                    st.rerun()
                if rating_cols[1].button("Like", key=f"like-{rating_key}", type="primary" if current_rating == "Like" else "secondary"):
                    rate_outfit(top, bottom, 1)
                    st.success("Saved. The app will remember this preference.")
                    st.rerun()
                if rating_cols[2].button("Not for me", key=f"dislike-{rating_key}", type="primary" if current_rating == "Not for me" else "secondary"):
                    rate_outfit(top, bottom, -1)
                    st.success("Saved. Similar outfits will rank lower.")
                    st.rerun()
            st.divider()

with tabs[1]:
    st.subheader("Trip planner chat")
    if "planner_messages" not in st.session_state:
        st.session_state["planner_messages"] = [
            {
                "role": "assistant",
                "content": "Tell me what to pack, for example: vacation for 3 days with 1 shorts, 1 skirt, 1 jacket, and a few more tops.",
            }
        ]

    for message in st.session_state["planner_messages"]:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    prompt = st.chat_input("Ask for a trip outfit plan")
    if prompt:
        st.session_state["planner_messages"].append({"role": "user", "content": prompt})
        plan = build_trip_plan(items, prompt)
        missing_text = ""
        if plan["missing"]:
            missing_bits = [f"{count} more {category}" for category, count in plan["missing"].items()]
            missing_text = " Missing from wardrobe: " + ", ".join(missing_bits) + "."
        response = f"I found a {plan['days']}-day {plan['occasion']} plan from your saved wardrobe.{missing_text}"
        st.session_state["planner_messages"].append({"role": "assistant", "content": response})
        st.rerun()

    if len(st.session_state.get("planner_messages", [])) > 1:
        latest_user_prompt = next(
            (message["content"] for message in reversed(st.session_state["planner_messages"]) if message["role"] == "user"),
            "",
        )
        plan = build_trip_plan(items, latest_user_prompt)

        st.write("Packing list")
        for category, selected in plan["packing_list"].items():
            names = ", ".join(item.name for item in selected) if selected else "not found"
            st.write(f"- {category}: {names}")

        st.write("Day-by-day outfits")
        for outfit in plan["outfits"]:
            cols = st.columns(3)
            pieces = [("Top", outfit["top"]), ("Bottom", outfit["bottom"]), ("Jacket", outfit["jacket"])]
            for col, (label, item) in zip(cols, pieces):
                with col:
                    if item:
                        st.image(item.image_path, caption=f"Day {outfit['day']} {label}: {item.name}", width="stretch")
                    else:
                        st.info(f"Day {outfit['day']} {label}: not selected")

with tabs[2]:
    if not catalog_rows:
        st.info("Your wardrobe is empty. Add a few clothing photos from the sidebar.")
    else:
        st.subheader("Your clothing photos")
        gallery_cols = st.columns(4)
        for index, item in enumerate(items):
            with gallery_cols[index % 4]:
                sleeve_text = f" · {item.sleeve_length}" if item.category in TOP_CATEGORIES and item.sleeve_length != "not applicable" else ""
                st.image(item.image_path, caption=f"{item.name} · {item.category} · {item.fit} · {item.length}{sleeve_text}", width="stretch")

        table = pd.DataFrame(
            [
                {
                    "name": item.name,
                    "category": item.category,
                    "fit": item.fit,
                    "length": item.length,
                    "sleeve": item.sleeve_length,
                    "color": item.color_name,
                    "notes": item.notes,
                }
                for item in items
            ]
        )
        st.dataframe(table, width="stretch", hide_index=True)

        for item in items:
            with st.expander(item.name):
                cols = st.columns([1, 2])
                with cols[0]:
                    st.image(item.image_path, width="stretch")
                with cols[1]:
                    name = st.text_input("Name", item.name, key=f"name-{item.id}")
                    category = st.selectbox("Category", CATEGORIES, index=CATEGORIES.index(item.category) if item.category in CATEGORIES else 0, key=f"cat-{item.id}")
                    fit = st.selectbox("Fit", FITS, index=FITS.index(item.fit) if item.fit in FITS else 0, key=f"fit-{item.id}")
                    length = st.selectbox("Length", LENGTHS, index=LENGTHS.index(item.length) if item.length in LENGTHS else 0, key=f"length-{item.id}")
                    sleeve_length = st.selectbox(
                        "Sleeve length",
                        SLEEVE_LENGTHS,
                        index=SLEEVE_LENGTHS.index(item.sleeve_length) if item.sleeve_length in SLEEVE_LENGTHS else 0,
                        key=f"sleeve-{item.id}",
                    )
                    color = st.text_input("Color", item.color_name, key=f"color-{item.id}")
                    notes = st.text_area("Notes", item.notes, key=f"notes-{item.id}")
                    action_cols = st.columns(2)
                    if action_cols[0].button("Save", key=f"save-{item.id}"):
                        for field, value in {
                            "name": name,
                            "category": category,
                            "fit": fit,
                            "length": length,
                            "sleeve_length": sleeve_length,
                            "color_name": color,
                            "notes": notes,
                        }.items():
                            update_item(item.id, field, value)
                        st.rerun()
                    if action_cols[1].button("Delete", key=f"delete-{item.id}"):
                        delete_item(item.id)
                        st.rerun()
