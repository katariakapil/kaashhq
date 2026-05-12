"""
Format Etsy product DESCRIPTION into Shopify Body (HTML) for SEO-friendly structure.

Matches the style used in shopify_import_seo_updated CSV:
  - Intro copy as <p> paragraphs
  - <hr>
  - <h2>Product Details</h2>
  - <p><strong>Label:</strong> value</p> rows (Materials from Etsy when present)
  - <hr>
  - Standard California shipping line
"""

from __future__ import annotations

import html
import re

_PRODUCT_DETAILS_H2 = re.compile(
    r"<h2[^>]*>\s*Product Details\s*</h2>",
    re.IGNORECASE,
)
_HAS_BLOCK_HTML = re.compile(
    r"<\s*(p|div|ul|ol|h[1-6]|table|section|article)\b",
    re.IGNORECASE,
)
_SHIPPING_SNIPPET = (
    '<p>🚚 <strong>Ships fast from California, USA</strong> — quick &amp; '
    "reliable delivery across the US.</p>"
)


def _normalize_intro(text: str) -> str:
    """Turn plain text into <p> blocks; leave existing structured HTML as-is."""
    t = (text or "").strip()
    if not t:
        return ""
    if _HAS_BLOCK_HTML.search(t):
        return t
    paras = [p.strip() for p in re.split(r"\n\s*\n+", t) if p.strip()]
    if not paras:
        paras = [t]
    return "".join(f"<p>{html.escape(p)}</p>\n" for p in paras)


def _has_shipping_footer(text: str) -> bool:
    return "Ships fast from California" in text or "quick &amp; reliable delivery" in text


def format_shopify_product_description(
    description: str,
    materials: str = "",
) -> str:
    """
    Build Body (HTML) like the SEO import template.

    If description already includes a Product Details section, only the shipping
    footer is added when missing.
    """
    intro = _normalize_intro(description)
    materials = (materials or "").strip()

    parts: list[str] = []
    if intro:
        parts.append(intro.rstrip())

    has_details = bool(_PRODUCT_DETAILS_H2.search(intro))

    if not has_details:
        block: list[str] = ["<hr>", "<h2>Product Details</h2>"]
        if materials:
            block.append(f"<p><strong>Materials:</strong> {html.escape(materials)}</p>")
        block.append("<hr>")
        block.append(_SHIPPING_SNIPPET)
        parts.append("\n".join(block))
    else:
        combined = "\n".join(parts)
        if not _has_shipping_footer(combined):
            parts.append("<hr>")
            parts.append(_SHIPPING_SNIPPET)

    return "\n".join(parts).strip()
