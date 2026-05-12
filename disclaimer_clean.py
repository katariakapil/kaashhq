"""
Strip standard product disclaimer blocks from descriptions.
Logic aligned with remove_disclaimer_products.py and remove_disclaimer_products (2).py.
"""

import re

# Broad HTML block: optional <br>, optional <strong>Disclaimer</strong>, through </p> or </div>
DISCLAIMER_BLOCK_RE = re.compile(
    r"(<br[^>]*>)?\s*(?:<strong>)?Disclaimer(?:</strong>)?[\s\S]*?(?=</p>|</div>|$)",
    re.IGNORECASE | re.DOTALL,
)

DISCLAIMER_PATTERN = re.compile(
    r"Disclaimer[\s\-–—]*For sizing please refer to the Size Chart"
    r".*?"
    r"(?:"
    r"(?=<)"
    r"|(?=\n\n)"
    r"|$"
    r")",
    re.IGNORECASE | re.DOTALL,
)

PLAIN_PATTERN = re.compile(
    r"Disclaimer[\s\-–—]*For sizing please refer to the Size Chart[^\n]*\n?",
    re.IGNORECASE,
)


def strip_disclaimer(body_html: str) -> str:
    """
    Remove disclaimer sections from product description (HTML or plain text).
    """
    if not body_html:
        return body_html

    cleaned = DISCLAIMER_BLOCK_RE.sub("", body_html)

    cleaned = re.sub(
        r"<(p|li|div|span)[^>]*>\s*Disclaimer[\s\-–—]*For sizing please refer to the Size Chart.*?</\1>",
        "",
        cleaned,
        flags=re.IGNORECASE | re.DOTALL,
    )

    if DISCLAIMER_PATTERN.search(cleaned):
        cleaned = DISCLAIMER_PATTERN.sub("", cleaned)

    if PLAIN_PATTERN.search(cleaned):
        cleaned = PLAIN_PATTERN.sub("", cleaned)

    cleaned = re.sub(r"<(p|li|div|span)[^>]*>\s*</\1>", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(\s*<br[^>]*>\s*)+$", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()
