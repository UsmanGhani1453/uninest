from fastapi import APIRouter

from app.services.areas import area_names, attribution, universities

router = APIRouter(prefix="/areas", tags=["areas"])


@router.get("")
async def list_areas() -> dict:
    """Lahore area names UniNest can place on the map, for the listing form's suggestions."""
    return {"areas": area_names(), "attribution": attribution()}


@router.get("/universities")
async def list_universities() -> list[dict]:
    """Main Lahore campuses students can search near: name, short name and map point."""
    return universities()
