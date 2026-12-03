"""Computer vision REST endpoints for TRAFFICMIND AI."""

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile

from app.schemas.traffic import RoadId
from app.schemas.vision import (
    CalibrationUpdateRequest,
    IntersectionCalibration,
    VisionConfigUpdate,
    VisionStatusResponse,
)
from app.services.dependencies import get_vision_service
from app.services.vision_service import VisionService

router = APIRouter(prefix="/api/vision", tags=["vision"])


@router.get(
    "/status",
    response_model=VisionStatusResponse,
    summary="Get computer vision status and latest detections",
)
async def get_vision_status(
    vision_service: VisionService = Depends(get_vision_service),
) -> VisionStatusResponse:
    """Return current CV pipeline state, configuration, and latest frame detections."""
    return await vision_service.get_status()


@router.post(
    "/start",
    response_model=VisionStatusResponse,
    summary="Start non-blocking computer vision capture and detection",
)
async def start_vision(
    vision_service: VisionService = Depends(get_vision_service),
) -> VisionStatusResponse:
    """Start background vision capture/inference thread."""
    return await vision_service.start()


@router.post(
    "/stop",
    response_model=VisionStatusResponse,
    summary="Stop computer vision capture and detection",
)
async def stop_vision(
    vision_service: VisionService = Depends(get_vision_service),
) -> VisionStatusResponse:
    """Stop background vision capture/inference thread safely."""
    return await vision_service.stop()


@router.post(
    "/config",
    response_model=VisionStatusResponse,
    summary="Update vision source, detector backend, threshold, resize, or interval",
)
async def update_vision_config(
    payload: VisionConfigUpdate,
    vision_service: VisionService = Depends(get_vision_service),
) -> VisionStatusResponse:
    """Apply runtime vision pipeline configuration changes."""
    return await vision_service.update_config(payload)


@router.post(
    "/upload",
    response_model=VisionStatusResponse,
    summary="Upload a recorded traffic video file for detection",
)
async def upload_vision_video(
    file: UploadFile = File(...),
    vision_service: VisionService = Depends(get_vision_service),
) -> VisionStatusResponse:
    """Save an uploaded video file and configure the vision pipeline to read from it."""
    content = await file.read()
    await vision_service.save_uploaded_video(
        file.filename or "uploaded_traffic.mp4",
        content,
    )
    return await vision_service.get_status()


@router.get(
    "/preview",
    summary="Get latest annotated frame preview image",
)
async def get_vision_preview(
    vision_service: VisionService = Depends(get_vision_service),
) -> Response:
    """Return the latest annotated video preview frame with bounding boxes."""
    image_bytes, media_type = await vision_service.get_latest_preview()
    return Response(content=image_bytes, media_type=media_type)


@router.get(
    "/calibration",
    response_model=IntersectionCalibration,
    summary="Get four-road polygon calibration",
)
async def get_vision_calibration(
    vision_service: VisionService = Depends(get_vision_service),
) -> IntersectionCalibration:
    """Return configured North/East/South/West polygons and smoothing settings."""
    return await vision_service.get_calibration()


@router.put(
    "/calibration",
    response_model=IntersectionCalibration,
    summary="Update and persist four-road polygon calibration",
)
async def update_vision_calibration(
    payload: CalibrationUpdateRequest,
    vision_service: VisionService = Depends(get_vision_service),
) -> IntersectionCalibration:
    """Persist updated road polygons, counting lines, and estimation settings."""
    return await vision_service.update_calibration(payload)


@router.post(
    "/calibration/reset",
    response_model=IntersectionCalibration,
    summary="Reset four-road calibration to defaults or uncalibrated state",
)
async def reset_vision_calibration(
    calibrated: bool = Query(
        default=True,
        description="True for default 4-way layout; False to mark all roads uncalibrated.",
    ),
    vision_service: VisionService = Depends(get_vision_service),
) -> IntersectionCalibration:
    """Reset road polygons to default cross layout or blank uncalibrated regions."""
    return await vision_service.reset_calibration(calibrated=calibrated)


@router.delete(
    "/calibration/{road_id}",
    response_model=IntersectionCalibration,
    summary="Clear calibration for a single road approach",
)
async def clear_road_calibration(
    road_id: RoadId,
    vision_service: VisionService = Depends(get_vision_service),
) -> IntersectionCalibration:
    """Mark the specified approach polygon uncalibrated (metrics become unavailable)."""
    return await vision_service.clear_road_calibration(road_id)
