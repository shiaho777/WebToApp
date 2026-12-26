from pathlib import Path


def app_icon_url(app_id: str, app_dir: Path) -> str | None:
    if (app_dir / "icon.png").is_file():
        return f"/a/{app_id}/icon.png"
    return None


def app_icon_fields(app_id: str, apps_dir: Path) -> dict:
    try:
        stat = (Path(apps_dir) / app_id / "icon.png").stat()
    except OSError:
        return {"icon_url": None, "icon_preview_url": None}
    version = f"{stat.st_mtime_ns:x}-{stat.st_size:x}"
    return {"icon_url": f"/a/{app_id}/icon.png", "icon_preview_url": f"/a/{app_id}/icon.webp?v={version}"}
