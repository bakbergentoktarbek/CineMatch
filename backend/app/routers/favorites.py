from .collections import collection_router
from ..models import Favorite
router=collection_router('favorites',Favorite)
