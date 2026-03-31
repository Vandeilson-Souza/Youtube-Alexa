"""Busca de vídeos no YouTube sem API oficial (via yt-dlp / extração de metadados)."""

from __future__ import annotations

import os
import time
from copy import deepcopy
from typing import Any

import yt_dlp

# cache em memória: mesma query repetida no CLI/skill evita novo round-trip ao YouTube
_SEARCH_CACHE: dict[tuple[str, int], tuple[float, list[dict[str, Any]]]] = {}


def _thumb_url(entry: dict[str, Any], video_id: str) -> str:
    if entry.get("thumbnail"):
        return str(entry["thumbnail"])
    thumbs = entry.get("thumbnails")
    if isinstance(thumbs, list) and thumbs:
        for t in reversed(thumbs):
            if isinstance(t, dict) and t.get("url"):
                return str(t["url"])
    return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"


def _search_cache_ttl_seconds() -> float:
    raw = (os.environ.get("SEARCH_CACHE_SECONDS") or "120").strip()
    try:
        return max(0.0, float(raw))
    except ValueError:
        return 120.0


def search_videos(query: str, max_results: int = 10, api_key: str | None = None) -> list[dict[str, Any]]:
    """
    Retorna lista de dicts: video_id, title, channel, thumbnail_url, watch_url, embed_url.

    O parâmetro api_key é ignorado (mantido só por compatibilidade de assinatura).

    Otimização: cache em memória (SEARCH_CACHE_SECONDS no .env, 0 desativa).
    """
    _ = api_key

    q = (query or "").strip()
    if not q:
        return []

    max_results = max(1, min(int(max_results), 50))
    cache_ttl = _search_cache_ttl_seconds()
    cache_key = (q.lower(), max_results)
    if cache_ttl > 0:
        hit = _SEARCH_CACHE.get(cache_key)
        if hit is not None:
            ts, data = hit
            if (time.monotonic() - ts) < cache_ttl:
                return deepcopy(data)

    search_url = f"ytsearch{max_results}:{q}"

    ydl_opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
        "skip_download": True,
        "extract_flat": True,
        "noplaylist": True,
        "socket_timeout": 15,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(search_url, download=False)
        except yt_dlp.utils.DownloadError as e:
            raise RuntimeError(str(e)) from e

    if not info:
        return []

    entries = info.get("entries")
    if not entries:
        return []

    out: list[dict[str, Any]] = []
    for entry in entries:
        if not entry or not isinstance(entry, dict):
            continue
        vid = entry.get("id")
        if not vid:
            continue
        vid = str(vid)
        channel = (
            entry.get("uploader")
            or entry.get("channel")
            or entry.get("channel_id")
            or ""
        )
        title = entry.get("title") or ""
        out.append(
            {
                "video_id": vid,
                "title": str(title),
                "channel": str(channel) if channel else "",
                "thumbnail_url": _thumb_url(entry, vid),
                "watch_url": f"https://www.youtube.com/watch?v={vid}",
                "embed_url": f"https://www.youtube.com/embed/{vid}",
            }
        )

    if cache_ttl > 0 and out:
        _SEARCH_CACHE[cache_key] = (time.monotonic(), deepcopy(out))

    return out
