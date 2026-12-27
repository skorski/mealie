from fastapi import APIRouter

from . import controller_pizza

router = APIRouter()

router.include_router(controller_pizza.router)
