import mimetypes
import os
import urllib.request
from pathlib import Path
from core.tools import validate_public_url, SafeRedirectHandler, BASE_DIR

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_IMAGE_SIZE = 5_000_000

def register_media_tools(registry):
    registry.register("image_search", "research", "Search for images. Arguments: query, max_results (1-8).", lambda a: image_search(a))
    registry.register("download_image", "workspace", "Download an image into the project. Arguments: url, path.", lambda a: download_image(registry, a))

def image_search(arguments):
    query = arguments.get("query")
    limit = arguments.get("max_results", 5)
    if not isinstance(query, str) or not query.strip() or len(query) > 300: raise ValueError("A valid image search query is required.")
    if type(limit) is not int or not 1 <= limit <= 8: raise ValueError("max_results must be between 1 and 8.")
    try:
        from ddgs import DDGS
        results = DDGS().images(query, max_results=limit)
        return {"query": query, "results": [{"title": r.get("title", ""), "image_url": r.get("image", ""), "source_url": r.get("url", "")} for r in results if r.get("image")]}
    except Exception as error:
        raise RuntimeError(f"Image search failed: {error}")

def download_image(registry, arguments):
    url, relative = arguments.get("url"), arguments.get("path")
    if not isinstance(url, str): raise ValueError("A public image URL is required.")
    if not isinstance(relative, str) or Path(relative).suffix.lower() not in IMAGE_EXTS: raise ValueError("Use a .jpg, .jpeg, .png, .webp or .gif destination.")
    validate_public_url(url)
    path = registry.safe_path(relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "Huss/1.0"})
    opener = urllib.request.build_opener(SafeRedirectHandler())
    created = False
    try:
        with opener.open(request, timeout=20) as response:
            kind = response.headers.get_content_type()
            if not kind.startswith("image/"): raise ValueError("URL did not return an image.")
            data = response.read(MAX_IMAGE_SIZE + 1)
        if not data or len(data) > MAX_IMAGE_SIZE: raise ValueError("Image is empty or exceeds 5 MB.")
        with path.open("xb") as file:
            created = True
            file.write(data)
        return {"success": True, "path": str(path.relative_to(BASE_DIR)), "bytes": len(data), "content_type": kind}
    except Exception:
        if created and path.is_file(): path.unlink()
        raise