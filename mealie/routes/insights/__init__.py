from fastapi import APIRouter

from . import controller_insights

router = APIRouter()

router.include_router(controller_insights.router)
