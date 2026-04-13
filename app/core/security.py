# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

import bleach
from markupsafe import Markup
import html
import re

# Limited, presentation-only tags compatible with the editor output.
ALLOWED_TAGS = [
    "p",
    "br",
    "strong",
    "em",
    "u",
    "s",
    "ul",
    "ol",
    "li",
    "a",
    "blockquote",
    "code",
    "pre",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "img",
    "span",
]

ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "rel"],
    "img": ["src", "alt", "width", "height"],
    # Allow harmless classes produced by the editor.
    "span": ["class"],
    "p": ["class"],
}

ALLOWED_PROTOCOLS = ["http", "https", "mailto"]


def sanitize_html(value: str) -> str:
    """Strip unsafe HTML while preserving basic formatting."""
    return bleach.clean(
        value or "",
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )


def sanitize_markup(value: str) -> Markup:
    """Return sanitized HTML marked safe for Jinja rendering."""
    return Markup(sanitize_html(value))


_BLOCK_TAG_RE = re.compile(r"</(p|div|h1|h2|h3|h4|h5|h6|li|br)?>", re.IGNORECASE)


def plain_preview(value: str) -> str:
    """Strip HTML to plain text, keeping line breaks for block elements."""
    if not value:
        return ""
    text = html.unescape(value)
    text = _BLOCK_TAG_RE.sub("\n", text)
    text = bleach.clean(text, tags=[], attributes={}, strip=True)
    # Collapse consecutive newlines to a single break and trim.
    text = re.sub(r"\n\s*\n+", "\n", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return text.strip()
