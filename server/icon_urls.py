from pathlib import Path
from urllib.parse import urlparse


def app_icon_url(app_id: str, target_url: str | None, apps_dir: Path, *, size: int = 128) -> str | None:
    icon_path = Path(apps_dir) / app_id / "icon.png"
    if icon_path.is_file():
        return f"/a/{app_id}/icon.png"
    return _fallback_icon_url(target_url, size)


def app_icon_fields(app_id: str, target_url: str | None, apps_dir: Path) -> dict:
    try:
        stat = (Path(apps_dir) / app_id / "icon.png").stat()
    except OSError:
        return {"icon_url": _fallback_icon_url(target_url, 128), "icon_preview_url": None}
    version = f"{stat.st_mtime_ns:x}-{stat.st_size:x}"
    return {"icon_url": f"/a/{app_id}/icon.png", "icon_preview_url": f"/a/{app_id}/icon.webp?v={version}"}


def _fallback_icon_url(target_url: str | None, size: int) -> str | None:
    host = urlparse(str(target_url or "")).hostname
    if not host:
        return None
    return f"https://www.google.com/s2/favicons?domain={host}&sz={size}"
