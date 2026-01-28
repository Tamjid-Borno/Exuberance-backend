"""
CMS Block Resolver for Landing Page

SINGLE SOURCE OF TRUTH for CMS serialization.
"""

from typing import Optional, Dict, Any


# ==================================================
# BLOCK TYPE CONSTANTS
# ==================================================
BLOCK_HERO = "hero"
BLOCK_MENU = "menu"
BLOCK_FEATURED = "featured"
BLOCK_HOT = "hot"
BLOCK_COMFORT_BLOCK = "comfort_block"
BLOCK_COMFORT_RAIL = "comfort_rail"


# ==================================================
# PUBLIC API
# ==================================================
def build_block_payload(block) -> Optional[Dict[str, Any]]:
    """
    Build lightweight CMS payload for a single landing block.

    RULES:
    - Payloads must be SMALL (IDs only)
    - No heavy data allowed
    - Must be frontend-safe
    """

    resolver = _BLOCK_RESOLVERS.get(block.block_type)

    if not resolver:
        _log("UNKNOWN_BLOCK_TYPE", block_id=block.id)
        return None

    try:
        payload = resolver(block)
    except Exception as exc:
        _log(
            "BLOCK_RESOLVER_EXCEPTION",
            block_id=block.id,
            error=str(exc),
        )
        return None

    if not payload or "type" not in payload:
        _log("BLOCK_SKIPPED", block_id=block.id)
        return None

    return payload


# ==================================================
# BLOCK RESOLVERS
# ==================================================
def _resolve_hero(block):
    return {"type": BLOCK_HERO}


def _resolve_menu(block):
    return {"type": BLOCK_MENU}


def _resolve_featured(block):
    return {"type": BLOCK_FEATURED}


def _resolve_hot(block):
    """
    🔥 HOT CATEGORIES BLOCK — CMS-CONTROLLED (COLLECTIVE)

    RULES:
    - hot block MUST have hot_category_block
    - CMS decides WHICH block appears WHERE
    - Categories inside the block are resolved later (atomic API)
    """

    if not block.hot_category_block:
        _log("HOT_CATEGORY_BLOCK_MISSING", block_id=block.id)
        return None

    return {
        "type": BLOCK_HOT,
        "hot_category_block_id": block.hot_category_block.pk,
    }


def _resolve_comfort_block(block):
    return {"type": BLOCK_COMFORT_BLOCK}


def _resolve_comfort_rail(block):
    if not block.comfort_rail:
        _log("COMFORT_RAIL_MISSING", block_id=block.id)
        return None

    return {
        "type": BLOCK_COMFORT_RAIL,
        "comfort_rail_id": block.comfort_rail.pk,
    }


# ==================================================
# RESOLVER REGISTRY
# ==================================================
_BLOCK_RESOLVERS = {
    BLOCK_HERO: _resolve_hero,
    BLOCK_MENU: _resolve_menu,
    BLOCK_FEATURED: _resolve_featured,
    BLOCK_HOT: _resolve_hot,                 # 🔥 UPDATED
    BLOCK_COMFORT_BLOCK: _resolve_comfort_block,
    BLOCK_COMFORT_RAIL: _resolve_comfort_rail,
}


# ==================================================
# LOGGER
# ==================================================
def _log(event: str, **data):
    print(f"[CMS:{event}]", data)
