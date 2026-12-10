from pathlib import Path
from urllib.parse import urlparse


def app_icon_url(app_id: str, target_url: str | None, apps_dir: Path, *, size: int = 128) -> str | None:
    icon_path = Path(apps_dir) / app_id / "icon.png"
    if icon_path.is_file():
        return f"/a/{app_id}/icon.png"
    host = urlparse(str(target_url or "")).hostname
    if not host:
        return None
    return f"https://www.google.com/s2/favicons?domain={host}&sz={size}"
