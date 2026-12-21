from fastapi import APIRouter

from app.services.areas import area_names, attribution

router = APIRouter(prefix="/areas", tags=["areas"])


@router.get("")
async def list_areas() -> dict:
    """Lahore area names UniNest can place on the map, for the listing form's suggestions."""
    return {"areas": area_names(), "attribution": attribution()}
