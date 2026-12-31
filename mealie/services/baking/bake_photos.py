"""Photos of a bake. The files are WebP images in the `bakes/<bake id>/` folder of the data directory."""

import shutil
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session

from mealie.core.config import get_app_dirs
from mealie.db.models.baking.bakes import BakeLogModel, BakeLogPhotoModel
from mealie.pkgs.img.minify import PillowMinifier
from mealie.routes._base.permissions import not_found
from mealie.schema.baking.bakes import BakePhotoOut, BakePhotoTag
from mealie.schema.response.responses import ErrorResponse
from mealie.services.baking.bakes import photo_out

MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_DIMENSION = 2048
WEBP_QUALITY = 80


def bake_photo_dir(bake_id: UUID) -> Path:
    return get_app_dirs().DATA_DIR / "bakes" / str(bake_id)


def _bad_image(message: str) -> HTTPException:
    return HTTPException(400, detail=ErrorResponse.respond(message=message))


def _open_image(data: bytes) -> Image.Image:
    if len(data) > MAX_PHOTO_BYTES:
        raise _bad_image("The photo is larger than 10 MB.")
    try:
        img = Image.open(BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError) as e:
        raise _bad_image("The file is not an image.") from e
    img.thumbnail((MAX_DIMENSION, MAX_DIMENSION))
    return img


class BakePhotoService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, bake: BakeLogModel, data: bytes, tag: BakePhotoTag) -> BakePhotoOut:
        img = _open_image(data)
        photo_id = uuid4()
        folder = bake_photo_dir(bake.id)
        folder.mkdir(parents=True, exist_ok=True)
        dest = PillowMinifier.to_webp(dest=folder / f"{photo_id}.webp", quality=WEBP_QUALITY, img=img)
        photo = BakeLogPhotoModel(
            session=self.session,
            id=photo_id,
            bake_log_id=bake.id,
            position=max((p.position for p in bake.photos), default=-1) + 1,
            tag=tag.value,
            file_name=dest.name,
        )
        self.session.add(photo)
        self.session.commit()
        return photo_out(photo)

    def delete(self, bake: BakeLogModel, photo_id: UUID) -> BakePhotoOut:
        photo = next((p for p in bake.photos if p.id == photo_id), None)
        if photo is None:
            raise not_found("Photo not found")
        out = photo_out(photo)
        (bake_photo_dir(bake.id) / photo.file_name).unlink(missing_ok=True)
        self.session.delete(photo)
        self.session.commit()
        return out

    @staticmethod
    def delete_all(bake_id: UUID) -> None:
        shutil.rmtree(bake_photo_dir(bake_id), ignore_errors=True)
