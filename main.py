import csv
import re
import pandas as pd

from disclaimer_clean import strip_disclaimer
from description_seo_format import format_shopify_product_description

# 1. Read the CSV files (added encoding here just in case)
try:
    df1 = pd.read_csv("EtsyListingsDownload-141.csv", encoding='utf-8')
    df2 = pd.read_csv("EtsyListingsDownload-142.csv", encoding='utf-8')
except UnicodeDecodeError:
    # Fallback for some Excel-exported CSVs
    df1 = pd.read_csv("EtsyListingsDownload-141.csv", encoding='cp1252')
    df2 = pd.read_csv("EtsyListingsDownload-142.csv", encoding='cp1252')

source_csv_file = "missing_rows.tsv"
target_csv_file = "upload_file_shopify130.csv"

# Compare only the first column
missing_rows = df2[~df2.iloc[:, 0].isin(df1.iloc[:, 0])]

# Create a new CSV file with missing rows (UTF-8 is default for to_csv)
missing_rows.to_csv("missing_rows.tsv", sep='\t', index=False, encoding='utf-8')

print("Missing rows saved to missing_rows.tsv")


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

try:
    # 2. Create a reader for the source TSV file
    with open(source_csv_file, 'r', encoding='utf-8', errors='ignore') as reader:
        csv_parser = csv.DictReader(reader, delimiter='\t')

        # 3. Create a writer for the target CSV file 
        # ADDED: encoding='utf-8' and errors='replace' to prevent the Emoji crash
        with open(target_csv_file, 'w', newline='', encoding='utf-8', errors='replace') as writer:
            fieldnames = [
                "Handle", "Title", "Body (HTML)", "Vendor", "Product Category",
                "Type", "Tags", "Published", "Image Src", "Image Position",
                "Image Alt Text", "Status", "Variant Price", "Variant Inventory Qty", 
                "Variant SKU", "Variant Inventory Tracker", "Option1 Name", 
                "Option1 Value", "Option2 Name", "Option2 Value", "Variant Grams", "Collection"
            ]
            
            # Note: Removed the duplicate "Product Category" in your list which causes errors
            csv_printer = csv.DictWriter(writer, fieldnames=fieldnames)
            csv_printer.writeheader()

            for record in csv_parser:
                handle = str(record.get("TITLE", "")).replace(" ", "-").lower()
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
                if not image_srcs:
                    image_srcs = [""]

                variants = _build_shopify_variants(record)
                for variant_index, variant in enumerate(variants):
                    csv_printer.writerow({
                        "Handle": handle,
                        "Title": title if variant_index == 0 else "",
                        "Body (HTML)": description if variant_index == 0 else "",
                        "Vendor": "",
                        "Product Category": "New Arrival",
                        "Type": "",
                        "Tags": tags if variant_index == 0 else "",
                        "Published": "TRUE" if variant_index == 0 else "",
                        "Image Src": image_srcs[0] if variant_index == 0 else "",
                        "Image Position": "1" if variant_index == 0 and image_srcs[0] else "",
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
                        "Collection": "New Arrival"
                    })

                for image_index, image_src in enumerate(image_srcs[1:], start=2):
                    csv_printer.writerow({
                        "Handle": handle,
                        "Image Src": image_src,
                        "Image Position": str(image_index),
                        **{fn: "" for fn in fieldnames if fn not in ["Handle", "Image Src", "Image Position"]}
                    })

    print("Conversion completed successfully.")
except IOError as e:
    print("I/O error:", e)