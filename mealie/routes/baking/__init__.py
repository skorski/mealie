from fastapi import APIRouter

from . import controller_bakes, controller_baking, controller_batches, controller_food_flavor

router = APIRouter()

router.include_router(controller_baking.router)
router.include_router(controller_batches.router)
router.include_router(controller_bakes.router)
router.include_router(controller_food_flavor.router)
