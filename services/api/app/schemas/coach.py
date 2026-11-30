from typing import List, Optional
from pydantic import BaseModel, Field


class BerthInfo(BaseModel):
    berth_number: int
    berth_type: str = Field(..., description="'LOWER', 'MIDDLE', 'UPPER', 'SIDE_LOWER', 'SIDE_UPPER'")
    cabin_number: int
    has_window: bool = True
    has_charging_port: bool = True


class CoachFacility(BaseModel):
    facility_type: str = Field(..., description="'WASHROOM', 'DOOR', 'EMERGENCY_EXIT', 'LUGGAGE_RACK'")
    location_description: str


class CoachLayout(BaseModel):
    coach_code: str = Field(..., description="e.g. 'B4'")
    coach_type: str = Field(..., description="e.g. 'LHB_3AC', 'LHB_2AC', 'LHB_SL'")
    display_title: str
    total_berths: int
    berths: List[BerthInfo]
    facilities: List[CoachFacility]
    has_3d_asset: bool = True
    model_asset_url: Optional[str] = "/models/lhb_3ac_coach.glb"
    is_approximate: bool = False
    disclaimer: str = "Coach layouts represent standard Indian Railways LHB rake specifications."
