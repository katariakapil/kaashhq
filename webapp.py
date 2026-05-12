"""
Web app for comparing Etsy listing CSVs and showing new listings ready for Shopify import.
Baseline logic from main.py (CLI).
"""

import io
import re
import sys
from typing import List

try:
    from flask import Flask, render_template, request, jsonify
except ImportError:
    print("=" * 60)
    print("ERROR: Flask is not installed!")
    print("=" * 60)
    print(f"Python executable: {sys.executable}")
    print(f"Python version: {sys.version}")
    print()
    print("To install Flask, run one of these commands:")
    print(f"  {sys.executable} -m pip install flask")
    print(f"  {sys.executable} -m pip install -r requirements.txt")
    print()
    print("Or run: test_setup.bat to verify your setup")
    sys.exit(1)

from disclaimer_clean import strip_disclaimer
from description_seo_format import format_shopify_product_description

try:
    import pandas as pd
except ImportError:
    print("=" * 60)
    print("ERROR: pandas is not installed!")
    print("=" * 60)
    print(f"Python executable: {sys.executable}")
    print(f"Python version: {sys.version}")
    print()
    print("To install pandas, run:")
    print(f"  {sys.executable} -m pip install pandas")
    print(f"  {sys.executable} -m pip install -r requirements.txt")
    print()
    print("Or run: test_setup.bat to verify your setup")
    sys.exit(1)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB


SHOPIFY_FIELDS = [
    "Handle", "Title", "Body (HTML)", "Vendor", "Product Category",
    "Type", "Tags", "Published", "Image Src", "Image Position",
    "Image Alt Text", "Status", "Variant Price", "Variant Inventory Qty",
    "Variant SKU", "Variant Inventory Tracker", "Option1 Name",
    "Option1 Value", "Option2 Name", "Option2 Value", "Variant Grams", "Collection",
]


def _read_csv(file_storage, encoding="utf-8"):
    """Read CSV from uploaded file; fallback through common encodings."""
    raw = file_storage.read()
    last_error = None

    encodings = (
        encoding,
        "utf-8-sig",
        "utf-16",
        "utf-16le",
        "utf-16be",
        "cp1252",
        "latin1",
    )

    for enc in encodings:
        try:
            return pd.read_csv(
                io.BytesIO(raw),
                encoding=enc,
                encoding_errors="strict",
            )
        except Exception as exc:
            last_error = exc
            continue

    try:
        text = raw.decode("utf-8", errors="replace")
        return pd.read_csv(io.StringIO(text))
    except Exception as exc:
        last_error = exc

    raise ValueError(
        "Unable to decode CSV file with utf-8, utf-8-sig, utf-16, cp1252, or latin1 encoding."
    ) from last_error


def _safe_str(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    s = str(val)
    return s.replace("\x00", "") if s else ""


def _split_csv_values(value):
    if value is None:
        return []
    return [item.strip() for item in str(value).split(",") if item.strip()]


def _extract_color_from_description(description):
    if not description:
        return ""
    patterns = [
        r'Kurta Color\s*:\s*(.+)',
        r'Churidar Pajama Color\s*:\s*(.+)',
        r'Pajama Color\s*:\s*(.+)',
        r'Color\s*:\s*(.+)',
        r'Kurta Colour\s*:\s*(.+)',
        r'Colour\s*:\s*(.+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, description, flags=re.IGNORECASE)
        if match:
            value = match.group(1).strip()
            value = re.split(r'\r?\n', value)[0].strip()
            value = re.sub(r'[\.;,]*$', '', value).strip()
            if value:
                return value
    return ""


def _build_shopify_variants(record):
    var1_name = record.get("VARIATION 1 NAME", "") or "Size"
    var1_values = _split_csv_values(record.get("VARIATION 1 VALUES", ""))
    var2_name = record.get("VARIATION 2 NAME", "")
    var2_values = _split_csv_values(record.get("VARIATION 2 VALUES", ""))
    skus = _split_csv_values(record.get("SKU", ""))
    color_value = _extract_color_from_description(record.get("DESCRIPTION", ""))

    if not var2_name or not var2_values:
        if color_value:
            var2_name = var2_name or "Color"
            var2_values = [color_value]
    elif len(var2_values) != len(var1_values):
        if color_value:
            var2_name = "Color"
            var2_values = [color_value]

    variants = []
    if var1_values:
        for idx, option1 in enumerate(var1_values):
            sku = skus[idx] if idx < len(skus) else ""
            option2 = ""
            if var2_name and var2_values:
                if len(var2_values) == len(var1_values):
                    option2 = var2_values[idx]
                else:
                    option2 = var2_values[0]

            variants.append({
                "Option1 Name": var1_name,
                "Option1 Value": option1,
                "Option2 Name": var2_name if option2 else "",
                "Option2 Value": option2,
                "Variant SKU": sku,
            })
    else:
        variant = {
            "Option1 Name": "Size",
            "Option1 Value": "One Size",
            "Option2 Name": "",
            "Option2 Value": "",
            "Variant SKU": skus[0] if skus else "",
        }
        if var2_name and var2_values:
            variant["Option2 Name"] = var2_name
            variant["Option2 Value"] = var2_values[0]
        variants.append(variant)

    return variants


def etsy_to_shopify_rows(missing_df: pd.DataFrame) -> List[dict]:
    """
    Convert Etsy missing-rows DataFrame to Shopify-ready rows (list of dicts).
    Mirrors main.py logic (TSV -> Shopify CSV).
    """
    rows = []
    cols = list(missing_df.columns)
    for _, r in missing_df.iterrows():
        record = {c: _safe_str(r[c]) for c in cols}

        handle = str(record.get("TITLE", "")).replace(" ", "-").lower() or "product"
        title = record.get("TITLE", "")
        description = format_shopify_product_description(
            strip_disclaimer(record.get("DESCRIPTION", "")),
            materials=record.get("MATERIALS", ""),
        )
        tags = record.get("TAGS", "")
        price = record.get("PRICE", "")
        image_srcs = [
            (record.get(f"IMAGE{i}") or "").strip()
            for i in range(1, 11)
            if (record.get(f"IMAGE{i}") or "").strip()
        ]

        variants = _build_shopify_variants(record)
        if not image_srcs:
            image_srcs = [""]

        for variant_index, variant in enumerate(variants):
            row = {
                "Handle": handle,
                "Title": title if variant_index == 0 else "",
                "Body (HTML)": description if variant_index == 0 else "",
                "Vendor": "",
                "Product Category": "New Arrival",
                "Type": "",
                "Tags": tags if variant_index == 0 else "",
                "Published": "TRUE" if variant_index == 0 else "",
                "Image Src": image_srcs[0] if variant_index == 0 else "",
                "Image Position": "1" if variant_index == 0 and image_srcs else "",
                "Image Alt Text": "",
                "Status": "draft" if variant_index == 0 else "",
                "Variant Price": price,
                "Variant Inventory Qty": "1",
                "Variant SKU": variant["Variant SKU"],
                "Variant Inventory Tracker": "shopify",
                "Option1 Name": variant["Option1 Name"],
                "Option1 Value": variant["Option1 Value"],
                "Option2 Name": variant["Option2 Name"],
                "Option2 Value": variant["Option2 Value"],
                "Variant Grams": "907",
                "Collection": "New Arrival",
            }
            rows.append(row)

        # Add additional image-only rows after variants if there are multiple images.
        for image_index, image_src in enumerate(image_srcs[1:], start=2):
            image_row = {f: "" for f in SHOPIFY_FIELDS}
            image_row["Handle"] = handle
            image_row["Image Src"] = image_src
            image_row["Image Position"] = str(image_index)
            rows.append(image_row)

    return rows


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/compare", methods=["POST"])
def compare():
    old_file = request.files.get("old_file")
    new_file = request.files.get("new_file")

    if not old_file or not new_file:
        return jsonify({"error": "Please upload both Old Etsy CSV and New Etsy CSV."}), 400

    if old_file.filename == "" or new_file.filename == "":
        return jsonify({"error": "Please select both files."}), 400

    try:
        df_old = _read_csv(old_file)
        df_new = _read_csv(new_file)
    except Exception as e:
        return jsonify({"error": f"Could not read CSV files: {e}"}), 400

    if df_old.empty or df_new.empty:
        return jsonify({"error": "One or both CSVs are empty."}), 400

    # Compare first column (TITLE)
    col0 = df_new.columns[0]
    if col0 not in df_old.columns:
        return jsonify({"error": f"Old CSV missing first column '{col0}'."}), 400

    missing = df_new[~df_new.iloc[:, 0].isin(df_old.iloc[:, 0])]

    if missing.empty:
        return jsonify({
            "new_listings": [],
            "count": 0,
            "message": "No new listings. All titles in the new file exist in the old file.",
        })

    shopify_rows = etsy_to_shopify_rows(missing)

    # Sanitize for JSON (strip problematic chars in HTML etc.)
    def _clean(r):
        out = {}
        for k, v in r.items():
            s = _safe_str(v)
            if "\ufffd" in s:
                s = s.replace("\ufffd", "?")
            out[k] = s
        return out

    cleaned = [_clean(r) for r in shopify_rows]

    return jsonify({
        "new_listings": cleaned,
        "count": len(cleaned),
        "unique_products": missing.shape[0],
    })


if __name__ == "__main__":
    app.run(debug=True, port=5000)
