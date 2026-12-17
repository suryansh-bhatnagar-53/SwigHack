"""Campus + restaurant discovery routes (Phases 2-3). Owner: Person B.

Planned endpoints:
    GET /api/campus              campus spots, hostel gate times, class slots (app/data/campus.json)
    GET /api/restaurants         ?lat&lng&need_by... -> distance, ETA range, open/closed, deadline badge
    GET /api/restaurants/{id}    restaurant + menu grouped into sections

Rule: restaurant data comes only from the provider (Depends(get_provider)), never from JSON files.
"""
from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["discovery"])
