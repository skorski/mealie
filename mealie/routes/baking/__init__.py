from fastapi import APIRouter

from . import controller_baking, controller_food_flavor

router = APIRouter()

router.include_router(controller_baking.router)
router.include_router(controller_food_flavor.router)
