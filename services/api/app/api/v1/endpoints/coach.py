from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.coach import BerthInfo, CoachFacility, CoachLayout

router = APIRouter()


@router.get(
    "/layouts/{coach_type}",
    response_model=CoachLayout,
    status_code=status.HTTP_200_OK,
    summary="Get 3D coach layout and berth configuration",
    description="Retrieve 3D model asset coordinates, berth matrices, and washroom/door positions for Find My Berth.",
)
async def get_coach_layout(
    coach_type: str = "LHB_3AC",
    highlight_berth: Optional[int] = Query(default=34, description="Berth number to highlight in 3D scene"),
) -> CoachLayout:
    # Standard 72-berth LHB AC 3-Tier configuration
    berths: List[BerthInfo] = []
    types = ["LOWER", "MIDDLE", "UPPER", "LOWER", "MIDDLE", "UPPER", "SIDE_LOWER", "SIDE_UPPER"]

    for b in range(1, 73):
        berth_idx = (b - 1) % 8
        cabin = ((b - 1) // 8) + 1
        b_type = types[berth_idx]
        has_win = b_type in ["LOWER", "SIDE_LOWER", "SIDE_UPPER"]
        berths.append(
            BerthInfo(
                berth_number=b,
                berth_type=b_type,
                cabin_number=cabin,
                has_window=has_win,
                has_charging_port=True,
            )
        )

    facilities = [
        CoachFacility(facility_type="DOOR", location_description="Main entry door left & right (Front end)"),
        CoachFacility(facility_type="WASHROOM", location_description="2 Indian Style Washrooms (Front end)"),
        CoachFacility(facility_type="WASHROOM", location_description="1 Western Style + 1 Indian Washroom (Rear end)"),
        CoachFacility(facility_type="DOOR", location_description="Exit door left & right (Rear end)"),
        CoachFacility(facility_type="EMERGENCY_EXIT", location_description="Emergency window exit at Cabin 4 & 5"),
    ]

    return CoachLayout(
        coach_code="B4",
        coach_type=coach_type.upper(),
        display_title="LHB AC 3-Tier Coach (72 Berths)",
        total_berths=72,
        berths=berths,
        facilities=facilities,
        has_3d_asset=True,
        model_asset_url="/models/lhb_3ac_coach.glb",
        is_approximate=False,
    )
