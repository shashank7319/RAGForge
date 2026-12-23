"""
RAGForge Versioned API Router

Aggregates all /api/v1 routes into a single router included by main.py.
"""

from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.api.v1.routes.api_keys import router as api_keys_router
from app.api.v1.routes.auth import router as auth_router
from app.api.v1.routes.chat import router as chat_router
from app.api.v1.routes.documents import router as documents_router
from app.api.v1.routes.evaluation import router as evaluation_router
from app.api.v1.routes.knowledge_bases import router as knowledge_bases_router
from app.api.v1.routes.organizations import router as organizations_router
from app.api.v1.routes.public_rag import router as public_rag_router
from app.api.v1.routes.tenderlens import router as tenderlens_router

api_router = APIRouter(prefix="/api/v1")

# Health checks (versioned)
api_router.include_router(health_router, prefix="/health", tags=["Health"])

# Authentication
api_router.include_router(auth_router, prefix="/auth", tags=["Authentication"])

# Organizations and Memberships
api_router.include_router(organizations_router, prefix="/organizations", tags=["Organizations"])

# Knowledge Bases (nested under /organizations)
api_router.include_router(knowledge_bases_router, prefix="/organizations", tags=["Knowledge Bases"])

# Documents (nested under /organizations)
api_router.include_router(documents_router, prefix="/organizations", tags=["Documents"])

# Chat & Grounded Q&A (nested under /organizations)
api_router.include_router(chat_router, prefix="/organizations", tags=["Chat"])

# API Keys (nested under /organizations)
api_router.include_router(api_keys_router, prefix="/organizations", tags=["API Keys"])

# Evaluation & Analytics (nested under /organizations)
api_router.include_router(
    evaluation_router, prefix="/organizations", tags=["Evaluation & Analytics"]
)

# TenderLens - Government Tender Intelligence (nested under /organizations)
api_router.include_router(tenderlens_router, prefix="/organizations", tags=["TenderLens"])

# TenderLens - Government Tender Intelligence (nested under /organizations)
api_router.include_router(tenderlens_router, prefix="/organizations", tags=["TenderLens"])

# External Public RAG-as-a-Service Endpoints
api_router.include_router(public_rag_router, tags=["External RAG API"])
