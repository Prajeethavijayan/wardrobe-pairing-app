# Phase 1: Local Wardrobe Pairing App

## Goal

Build a simple local app to catalog wardrobe photos, edit clothing tags, and generate outfit ideas.

## What This Phase Includes

- Upload clothing photos locally.
- Store uploaded images in `data/uploads/`.
- Store wardrobe details in `data/wardrobe.json`.
- Skip duplicate image uploads using file hashes.
- Edit item name, category, fit, length, color, and notes.
- Recommend outfit pairings using rule-based scoring.
- Boost the user's preferred pairing: cropped tops with full-length relaxed pants.
- Plan simple trips with a chat-style rule-based planner.

## App Flow

```mermaid
flowchart TD
    A["Start Streamlit app"] --> B["Load wardrobe.json"]
    B --> C["Upload clothing photos"]
    C --> D["Save image locally"]
    D --> E["Check duplicate file hash"]
    E --> F["Estimate dominant color"]
    F --> G["Save item metadata"]
    G --> H["User edits wardrobe tags"]
    H --> I["Generate outfit suggestions"]
    H --> J["Generate trip packing plan"]
```

## Main Files

- `app.py`: Streamlit user interface, uploads, wardrobe editor, outfit tab, and trip planner.
- `style_rules.py`: Outfit scoring and style preference logic.
- `image_utils.py`: Image saving and dominant color extraction.
- `requirements.txt`: Python dependencies.
- `data/wardrobe.json`: Local wardrobe metadata. This is ignored by Git for privacy.
- `data/uploads/`: Local uploaded images. This is ignored by Git for privacy.

## Technical Notes

- This phase is local and rule-based.
- No AI vision is used yet.
- No real LLM chatbot is used yet.
- No RAG is used yet.
- No MCP server is used inside the app.
- The trip planner parses simple text patterns and picks matching wardrobe items.

## Current Limitations

- Item category, fit, and length should be reviewed manually.
- Color detection is basic and may need correction.
- Accessories are saved, but not deeply styled yet.
- Trip planning is simple and does not understand complex natural language.

## Future Phase Ideas

- AI image tagging for category, color, fit, and length.
- Real chatbot integration.
- Better packing logic for weather, location, and occasion.
- Outfit favorites and feedback.
- Optional accessories and shoes in outfit recommendations.
