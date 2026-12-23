"""
API v1 Routes Package
"""

from app.api.v1.routes.auth import router as auth_router
from app.api.v1.routes.documents import router as documents_router
from app.api.v1.routes.knowledge_bases import router as knowledge_bases_router
from app.api.v1.routes.organizations import router as organizations_router
from app.api.v1.routes.tenderlens import router as tenderlens_router

__all__ = [
    "auth_router",
    "organizations_router",
    "knowledge_bases_router",
    "documents_router",
    "tenderlens_router",
]
