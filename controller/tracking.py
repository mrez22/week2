from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, status

from model.tracking import ResultTracking
from service.tracking import TrackingService

router = APIRouter()


@router.get("", response_model=List[ResultTracking])
async def get_tracking(imei: Optional[str] = None, limit: int = Query(100, ge=1, le=1000)):
    return await TrackingService.get_history(imei, limit)


@router.get("/latest/{imei}", response_model=ResultTracking)
async def get_latest(imei: str):
    data = await TrackingService.get_latest(imei)
    if data is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, {"message": f"no data for IMEI {imei}"})
    return data


router_tracking = router
