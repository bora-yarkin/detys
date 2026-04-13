# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

import json
import os
import time
import urllib.request
from typing import Dict, Any

REFRESH_SECONDS = 7 * 24 * 60 * 60  # weekly

ASSETS = [
    {
        "name": "bootstrap_css",
        "url": "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css",
        "path": ("static", "vendor", "bootstrap", "bootstrap.min.css"),
    },
    {
        "name": "bootstrap_css_map",
        "url": "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css.map",
        "path": ("static", "vendor", "bootstrap", "bootstrap.min.css.map"),
    },
    {
        "name": "bootstrap_js",
        "url": "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js",
        "path": ("static", "vendor", "bootstrap", "bootstrap.bundle.min.js"),
    },
    {
        "name": "bootstrap_js_map",
        "url": "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js.map",
        "path": ("static", "vendor", "bootstrap", "bootstrap.bundle.min.js.map"),
    },
    {
        "name": "fontawesome_css",
        "url": "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/css/all.min.css",
        "path": ("static", "vendor", "fontawesome", "css", "all.min.css"),
    },
    {
        "name": "fontawesome_brands",
        "url": "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/webfonts/fa-brands-400.woff2",
        "path": ("static", "vendor", "fontawesome", "webfonts", "fa-brands-400.woff2"),
    },
    {
        "name": "fontawesome_regular",
        "url": "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/webfonts/fa-regular-400.woff2",
        "path": ("static", "vendor", "fontawesome", "webfonts", "fa-regular-400.woff2"),
    },
    {
        "name": "fontawesome_solid",
        "url": "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/webfonts/fa-solid-900.woff2",
        "path": ("static", "vendor", "fontawesome", "webfonts", "fa-solid-900.woff2"),
    },
    {
        "name": "fontawesome_v4compat",
        "url": "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/webfonts/fa-v4compatibility.woff2",
        "path": ("static", "vendor", "fontawesome", "webfonts", "fa-v4compatibility.woff2"),
    },
    {
        "name": "sora_400",
        "url": "https://unpkg.com/@fontsource/sora@latest/files/sora-latin-400-normal.woff2",
        "path": ("static", "vendor", "fonts", "files", "sora-latin-400-normal.woff2"),
    },
    {
        "name": "sora_500",
        "url": "https://unpkg.com/@fontsource/sora@latest/files/sora-latin-500-normal.woff2",
        "path": ("static", "vendor", "fonts", "files", "sora-latin-500-normal.woff2"),
    },
    {
        "name": "sora_600",
        "url": "https://unpkg.com/@fontsource/sora@latest/files/sora-latin-600-normal.woff2",
        "path": ("static", "vendor", "fonts", "files", "sora-latin-600-normal.woff2"),
    },
    {
        "name": "sora_700",
        "url": "https://unpkg.com/@fontsource/sora@latest/files/sora-latin-700-normal.woff2",
        "path": ("static", "vendor", "fonts", "files", "sora-latin-700-normal.woff2"),
    },
    {
        "name": "spacegrotesk_400",
        "url": "https://unpkg.com/@fontsource/space-grotesk@latest/files/space-grotesk-latin-400-normal.woff2",
        "path": ("static", "vendor", "fonts", "files", "space-grotesk-latin-400-normal.woff2"),
    },
    {
        "name": "spacegrotesk_500",
        "url": "https://unpkg.com/@fontsource/space-grotesk@latest/files/space-grotesk-latin-500-normal.woff2",
        "path": ("static", "vendor", "fonts", "files", "space-grotesk-latin-500-normal.woff2"),
    },
    {
        "name": "spacegrotesk_600",
        "url": "https://unpkg.com/@fontsource/space-grotesk@latest/files/space-grotesk-latin-600-normal.woff2",
        "path": ("static", "vendor", "fonts", "files", "space-grotesk-latin-600-normal.woff2"),
    },
    {
        "name": "spacegrotesk_700",
        "url": "https://unpkg.com/@fontsource/space-grotesk@latest/files/space-grotesk-latin-700-normal.woff2",
        "path": ("static", "vendor", "fonts", "files", "space-grotesk-latin-700-normal.woff2"),
    },
    {
        "name": "quill_css",
        "url": "https://cdn.jsdelivr.net/npm/quill@2.0.3/dist/quill.snow.css",
        "path": ("static", "vendor", "quill", "quill.snow.css"),
    },
    {
        "name": "quill_css_map",
        "url": "https://cdn.jsdelivr.net/npm/quill@2.0.3/dist/quill.snow.css.map",
        "path": ("static", "vendor", "quill", "quill.snow.css.map"),
    },
    {
        "name": "quill_js",
        "url": "https://cdn.jsdelivr.net/npm/quill@2.0.3/dist/quill.min.js",
        "path": ("static", "vendor", "quill", "quill.min.js"),
    },
    {
        "name": "quill_js_map",
        "url": "https://cdn.jsdelivr.net/npm/quill@2.0.3/dist/quill.js.map",
        "path": ("static", "vendor", "quill", "quill.js.map"),
    },
    {
        "name": "quill_image_resize",
        "url": "https://unpkg.com/quill-image-resize-module@3.0.0/image-resize.min.js",
        "path": ("static", "vendor", "quill", "image-resize.min.js"),
    },
]

MANIFEST_PATH = os.path.join("static", "vendor", ".asset_manifest.json")


def _load_manifest(manifest_full_path: str) -> Dict[str, Any]:
    if os.path.exists(manifest_full_path):
        try:
            with open(manifest_full_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return {}
    return {}


def _save_manifest(manifest_full_path: str, data: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(manifest_full_path), exist_ok=True)
    with open(manifest_full_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def _download(url: str, dest: str) -> None:
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with urllib.request.urlopen(url) as response, open(dest, "wb") as out:
        out.write(response.read())


def ensure_frontend_assets(app, force: bool = False) -> None:
    """
    Download vendor JS/CSS/fonts locally if missing or stale.
    When force=True we bypass the refresh window to pull the latest bundle (used at startup + scheduler).
    """
    base = app.root_path
    if not app.config.get("ALLOW_REMOTE_ASSET_DOWNLOADS", False):
        # Only warn when files are missing; never pull from remote by default.
        missing = [
            asset["name"]
            for asset in ASSETS
            if not os.path.exists(os.path.join(base, *asset["path"]))
        ]
        if missing:
            app.logger.warning(
                "Remote asset download disabled; missing vendor files: %s",
                ", ".join(missing),
            )
        return

    manifest_path = os.path.join(base, MANIFEST_PATH)
    manifest = _load_manifest(manifest_path)
    now = time.time()
    refreshed = False

    for asset in ASSETS:
        target = os.path.join(base, *asset["path"])
        last_fetch = manifest.get(asset["name"], {}).get("fetched_at", 0)
        needs_fetch = (
            force
            or not os.path.exists(target)
            or (now - last_fetch) > REFRESH_SECONDS
        )
        if not needs_fetch:
            continue
        try:
            _download(asset["url"], target)
            manifest[asset["name"]] = {"fetched_at": now, "path": "/".join(asset["path"])}
            refreshed = True
            app.logger.info("Downloaded asset %s", asset["name"])
        except Exception as exc:
            app.logger.warning("Asset download failed for %s: %s", asset["name"], exc)

    if refreshed:
        _save_manifest(manifest_path, manifest)
