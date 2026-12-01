from pathlib import Path
from typing import Optional

from server.community_store import CommunityStore
from server.history_store import HistoryStore
from server.languages import MARKET_LANGUAGE_CODES


MARKET_PAGE_MAX = 60


def list_market(history: HistoryStore, community: CommunityStore, apps_dir: Path, *,
                tag: Optional[str], search: Optional[str], sort: str, language: Optional[str],
                limit: int, offset: int) -> dict:
    sort = sort if sort in ("downloads", "visits", "newest", "rating") else "newest"
    language = language if language in MARKET_LANGUAGE_CODES else None
    page_limit = max(1, min(limit, MARKET_PAGE_MAX))
    page_offset = max(0, offset)
    needle = (search or "").strip().lower()
    items = history.list_public_apps(tag=tag, sort=sort, limit=None)
    if language:
        items = [item for item in items if item.get("language_category") == language]

    creators = {}
    if needle:
        creators = community.creator_nums_map([item["app_id"] for item in items])
        number = needle.lstrip("#").lstrip("0")
        items = [item for item in items if _matches(item, creators.get(item["app_id"]) or {}, needle, number)]

    ratings = {}
    if sort == "rating":
        ratings = community.rating_stats_map([item["app_id"] for item in items])
        items.sort(key=lambda item: _rating_rank(item, ratings), reverse=True)

    total = len(items)
    page = items[page_offset:page_offset + page_limit]
    ids = [item["app_id"] for item in page]
    if not needle:
        creators = community.creator_nums_map(ids)
    if sort != "rating":
        ratings = community.rating_stats_map(ids)
    for item in page:
        app_id = item["app_id"]
        creator = creators.get(app_id) or {}
        stats = ratings.get(app_id) or {}
        recipe = item.get("recipe") or {}
        recipe.pop("edit_token", None)
        item.update(
            recipe=recipe,
            icon_url=f"/a/{app_id}/icon.png" if (apps_dir / app_id / "icon.png").is_file() else None,
            creator_num=creator.get("user_num"),
            creator_name=creator.get("name") or "",
            creator_avatar_url=creator.get("avatar_url"),
            rating_avg=stats.get("avg"),
            rating_count=stats.get("count", 0),
        )
    return {
        "items": page,
        "sort": sort,
        "language": language,
        "total": total,
        "offset": page_offset,
        "limit": page_limit,
        "has_more": page_offset + len(page) < total,
    }


def _matches(item: dict, creator: dict, needle: str, number: str) -> bool:
    fields = (item.get("name"), item.get("target_url"), creator.get("name"))
    return (any(needle in (value or "").lower() for value in fields)
            or number.isdecimal() and number == str(creator.get("user_num")))


def _rating_rank(item: dict, ratings: dict) -> tuple:
    stats = ratings.get(item["app_id"]) or {}
    return (stats.get("avg") is not None, stats.get("avg") or 0,
            stats.get("count") or 0, item.get("created_at") or "")
