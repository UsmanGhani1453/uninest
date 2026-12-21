from fastapi import APIRouter

from app.services.areas import area_points, attribution, universities

router = APIRouter(prefix="/areas", tags=["areas"])


@router.get("")
async def list_areas() -> dict:
    """Lahore areas UniNest can place on the map (name and centre), for the listing form."""
    return {"areas": area_points(), "attribution": attribution()}


@router.get("/universities")
async def list_universities() -> list[dict]:
    """Main Lahore campuses students can search near: name, short name and map point."""
    return universities()
