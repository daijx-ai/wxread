"""Download article images locally and rewrite Markdown links to the local files.

mmbiz.qpic.cn serves a "此图片来自微信公众平台，未经允许不可引用" placeholder when
it sees a foreign Referer, so we request without one.
"""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx

from .fetcher import DESKTOP_UA
from .parser import Article

_EXT = {"jpeg": "jpg", "jpg": "jpg", "png": "png", "gif": "gif", "webp": "webp", "svg": "svg", "bmp": "bmp"}


def _ext(url: str, content_type: str) -> str:
    fmt = parse_qs(urlsplit(url).query).get("wx_fmt", [""])[0].lower()
    if fmt in _EXT:
        return _EXT[fmt]
    sub = content_type.split("/")[-1].split(";")[0].lower()
    return _EXT.get(sub, "jpg")


def download_images(
    article: Article, out_dir: str | Path, timeout: float = 20.0, *, markdown_dir: Path | None = None
) -> Article:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}
    with httpx.Client(headers={"User-Agent": DESKTOP_UA}, timeout=timeout) as client:
        for i, url in enumerate(dict.fromkeys(article.images), 1):
            source = urlsplit(url)
            if source.scheme not in {"http", "https"} or source.hostname not in {
                "mmbiz.qpic.cn", "mmbiz.qlogo.cn", "wx.qlogo.cn", "res.wx.qq.com",
            }:
                continue
            try:
                resp = client.get(url)
                resp.raise_for_status()
            except httpx.HTTPError:
                continue
            mime = resp.headers.get("content-type", "").split(";")[0].lower()
            if not resp.content or not mime.startswith("image/"):
                continue
            name = f"{i:03d}_{hashlib.md5(url.encode()).hexdigest()[:8]}.{_ext(url, resp.headers.get('content-type', ''))}"
            (out / name).write_bytes(resp.content)
            mapping[url] = str(out / name)

    def repl(m: re.Match) -> str:
        local = mapping.get(m.group(2))
        if local is None:
            return m.group(0)
        if markdown_dir is not None:
            try:
                local = os.path.relpath(local, markdown_dir)
            except ValueError:  # Windows paths on separate drives
                local = Path(local).resolve().as_uri()
        target = local.replace("\\", "/").replace(" ", "%20").replace("#", "%23")
        return f"![{m.group(1)}]({target})"

    article.markdown = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", repl, article.markdown)
    article.images = [mapping.get(u, u) for u in article.images]
    return article
