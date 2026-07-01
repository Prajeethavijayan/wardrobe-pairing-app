# Wardrobe Pairing App

A local Streamlit app for cataloging clothes and suggesting top + pants pairings based on color harmony, fit, and styling rules for a thin figure.

## Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

If you already created the virtual environment earlier, run:

```bash
source .venv/bin/activate
streamlit run app.py
```

## Current Features

- Upload multiple clothing photos.
- Save items locally in `data/wardrobe.json`.
- Extract a dominant clothing color from each image.
- Edit item name, category, fit, color, and notes.
- Rank top + bottom outfits for casual, work, or evening.
- Favor proportion rules that usually work well for slim frames: one structured/fitted half plus one relaxed/straight/wide half.

## Good Next Upgrades

- Add AI vision auto-tagging for item type, fabric, cut, neckline, rise, and sleeve length.
- Add weather and occasion filters.
- Add saved favorite outfits.
- Add full-body outfit preview boards.
- Add personal feedback: like/dislike outfits so the ranking learns your taste.
