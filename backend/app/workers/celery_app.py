"""
RAGForge Celery Application — Stub.

PLACEHOLDER — Phase 4+.

This stub exists so the Celery app is importable and configurable from
Phase 1 onwards. Task registration begins in Phase 4.

Usage (when infrastructure is running):
    celery -A app.workers.celery_app worker --loglevel=info

NOTE: Celery on Windows requires the solo pool for local development:
    celery -A app.workers.celery_app worker --pool=solo --loglevel=info
"""

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def create_celery_app():
    """
    Create and configure the Celery application.

    Returns a Celery app instance configured from application settings.
    Returns None if Celery is not available (graceful degradation in Phase 1).
    """
    try:
        from celery import Celery  # type: ignore[import]

        celery_app = Celery(
            "ragforge",
            broker=settings.celery_broker_url,
            backend=settings.celery_result_backend,
        )

        celery_app.conf.update(
            # Serialization
            task_serializer="json",
            result_serializer="json",
            accept_content=["json"],
            # Timezone
            timezone="UTC",
            enable_utc=True,
            # Task behavior
            task_track_started=True,
            task_acks_late=True,
            worker_prefetch_multiplier=1,  # Fair task distribution
            # Result expiry
            result_expires=3600,  # 1 hour
        )

        # Task discovery
        celery_app.autodiscover_tasks(["app.workers"])

        logger.info("Celery app created and configured")
        return celery_app

    except ImportError:
        logger.warning("Celery not installed; background tasks unavailable")
        return None
    except Exception as exc:
        logger.warning("Celery app creation failed", extra={"error": str(exc)})
        return None


# Module-level instance for use with the celery CLI
celery_app = create_celery_app()
