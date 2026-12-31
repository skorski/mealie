from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import UUID4

from mealie.routes._base.permissions import not_found
from mealie.services.baking.bake_photos import bake_photo_dir

router = APIRouter(prefix="/bakes")


@router.get("/{bake_id}/{file_name}")
async def get_bake_photo(bake_id: UUID4, file_name: str):
    """Return a photo of a bake. This route is proxied in the docker image and should not hit the API in production."""
    folder = bake_photo_dir(bake_id).resolve()
    file = (folder / file_name).resolve()
    if file.parent != folder or file.suffix != ".webp":
        raise HTTPException(status.HTTP_400_BAD_REQUEST)
    if not file.is_file():
        raise not_found()
    return FileResponse(file, media_type="image/webp")
