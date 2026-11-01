#!/usr/bin/env python3
"""
Modul 8: SIAP TAYANG (Auto-Post · Instagram Graph API & Staging)
----------------------------------------------------------------
Menyiapkan bundel publikasi (Video 9:16, Cover 4:5, Caption) dan mendukung
auto-post langsung ke Instagram Reels melalui Instagram Graph API apabila
`IG_USER_ID` dan `IG_ACCESS_TOKEN` tersedia di environment.
"""

from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


def publish_to_instagram_reels(
    manifest_path: Path,
    video_public_url: str | None = None,
    cover_public_url: str | None = None,
) -> dict[str, Any]:
    """
    Unggah Reels ke Instagram Graph API (v21.0) jika kredensial tersedia,
    atau kembalikan status staged siap tayang.
    """
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    caption_text = Path(manifest["caption_file"]).read_text(encoding="utf-8")

    ig_user_id = os.environ.get("IG_USER_ID")
    ig_token = os.environ.get("IG_ACCESS_TOKEN")

    if not ig_user_id or not ig_token or not video_public_url:
        return {
            "mode": "STAGED_LOCAL_READY",
            "ready_to_publish": True,
            "video_9x16": manifest["video_9x16"],
            "cover_4x5": manifest["cover_4x5"],
            "caption": caption_text,
            "note": (
                "Bundel Siap Tayang lengkap (Video 9:16 + Cover 4:5 + Caption). "
                "Set IG_USER_ID, IG_ACCESS_TOKEN, dan URL publik untuk auto-post langsung ke Instagram API."
            ),
        }

    # Step 1: Create Reels media container
    create_url = f"https://graph.facebook.com/v21.0/{ig_user_id}/media"
    params: dict[str, str] = {
        "media_type": "REELS",
        "video_url": video_public_url,
        "caption": caption_text,
        "access_token": ig_token,
    }
    if cover_public_url:
        params["cover_url"] = cover_public_url

    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(create_url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        container_id = json.loads(resp.read().decode("utf-8"))["id"]

    # Step 2: Poll container status until FINISHED
    status_url = (
        f"https://graph.facebook.com/v21.0/{container_id}"
        f"?fields=status_code&access_token={urllib.parse.quote(ig_token)}"
    )
    for _ in range(20):
        with urllib.request.urlopen(status_url, timeout=15) as resp:
            st = json.loads(resp.read().decode("utf-8")).get("status_code")
        if st == "FINISHED":
            break
        time.sleep(3)

    # Step 3: Publish container
    pub_url = f"https://graph.facebook.com/v21.0/{ig_user_id}/media_publish"
    pub_data = urllib.parse.urlencode(
        {"creation_id": container_id, "access_token": ig_token}
    ).encode("utf-8")
    pub_req = urllib.request.Request(pub_url, data=pub_data, method="POST")
    with urllib.request.urlopen(pub_req, timeout=30) as resp:
        published = json.loads(resp.read().decode("utf-8"))

    return {
        "mode": "PUBLISHED_INSTAGRAM_API",
        "container_id": container_id,
        "media_id": published.get("id"),
        "video_9x16": manifest["video_9x16"],
        "cover_4x5": manifest["cover_4x5"],
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Modul 8: Siap Tayang / Auto-Post Instagram")
    parser.add_argument("--manifest", default="output/siap_tayang_manifest.json")
    args = parser.parse_args()

    res = publish_to_instagram_reels(Path(args.manifest))
    print(json.dumps(res, indent=2, ensure_ascii=False))
