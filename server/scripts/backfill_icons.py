import argparse
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from PIL import Image

from server.engine.app_icon import generate_app_icon
from server.engine.distiller import Distiller


def _read(path):
    if path.is_symlink():
        raise ValueError(f"Unexpected symlink at {path.name}")
    return path.read_bytes() if path.exists() else None


def _publish(path, original, content):
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".icon-update-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fchmod(fd, path.stat().st_mode & 0o777 if original is not None else 0o644)
            os.fsync(fd)
        if original is None:
            os.link(temporary, path)
        else:
            if _read(path) != original:
                raise RuntimeError(f"Concurrent update to {path.name}")
            os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def repair_app(folder, distiller, backup=None):
    if folder.is_symlink() or not re.fullmatch(r"[a-zA-Z0-9_-]{4,64}", folder.name):
        raise ValueError("Invalid app directory")
    raw = _read(folder / "recipe.json")
    recipe = json.loads(raw)
    if recipe.get("id") != folder.name:
        raise ValueError("Recipe and folder disagree")
    files = {name: _read(folder / name) for name in ("icon.png", "manifest.json", "pwa.html", "page.html")}
    url = f"/a/{folder.name}/icon.png"
    changes = {}
    icon = files["icon.png"]
    if icon is None:
        icon = generate_app_icon(recipe.get("name"), recipe.get("color"))
        changes["icon.png"] = icon
    if files["manifest.json"] is not None:
        manifest = json.loads(files["manifest.json"])
        icons = manifest.get("icons") or []
        if not icons or any("google.com/s2/favicons" in str(item.get("src")) for item in icons) or "icon.png" in changes:
            with Image.open(io.BytesIO(icon)) as image:
                sizes = f"{image.width}x{image.height}"
            manifest["icons"] = [{"src": url, "sizes": sizes, "type": "image/png", "purpose": "any maskable"}]
            changes["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2).encode()
    if files["pwa.html"] is not None:
        pwa = files["pwa.html"].decode()
        if "google.com/s2/favicons" in pwa or "manifest.json" in changes:
            pwa, count = re.subn(r'(<link rel="apple-touch-icon" href=")[^"]*"', rf'\g<1>{url}"', pwa)
            if count != 1 or "google.com/s2/favicons" in pwa:
                raise ValueError("Unrecognized PWA icon reference")
            pwa = pwa.replace('href="manifest.json"', 'href="manifest.json?v=local-icons"')
            changes["pwa.html"] = pwa.encode()
    page = files["page.html"]
    refresh = page is None or url.encode() not in page or b"google.com/s2/favicons" in page
    if refresh:
        changes["page.html"] = None
    if changes and backup is not None:
        saved = backup / folder.name
        saved.mkdir(mode=0o700)
        for name in changes:
            if files[name] is not None:
                shutil.copy2(folder / name, saved / name)
                if (saved / name).read_bytes() != files[name]:
                    raise RuntimeError(f"Backup failed for {name}")
        with (saved / "changes.jsonl").open("x") as log:
            for name, content in changes.items():
                if _read(folder / "recipe.json") != raw:
                    raise RuntimeError("Concurrent recipe update")
                if name == "page.html":
                    content = distiller.render_download_page(folder, recipe).encode()
                record = {"file": name, "created": files[name] is None, "sha256": hashlib.sha256(content).hexdigest()}
                log.write(json.dumps(record) + "\n")
                log.flush()
                _publish(folder / name, files[name], content)
    return list(changes)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apps-dir", type=Path, default=Path(__file__).resolve().parents[2] / "generated")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--backup-dir", type=Path)
    args = parser.parse_args()
    root = args.apps_dir.resolve(strict=True)
    backup = None
    if args.apply:
        if not args.backup_dir or args.backup_dir.resolve().is_relative_to(root):
            parser.error("Choose a new backup directory outside the app directory")
        backup = args.backup_dir.resolve()
        backup.mkdir(mode=0o700)
    distiller = Distiller()
    stats = Counter()
    for file in sorted(root.glob("*/recipe.json")):
        if file.parent.name.startswith("."):
            continue
        stats["checked"] += 1
        changed = repair_app(file.parent, distiller, backup)
        stats["affected"] += bool(changed)
        stats.update(changed)
    print(json.dumps({"applied": args.apply, **stats}))


if __name__ == "__main__":
    main()
