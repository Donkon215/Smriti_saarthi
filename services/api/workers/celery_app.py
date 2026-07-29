from celery import Celery

from ..config import get_settings

settings = get_settings()

celery_app = Celery(
    "vidyai",
    broker=settings.rabbitmq_url,
    backend=settings.redis_url,
    include=[
        "services.api.workers.video_worker",
        "services.api.workers.scheduler_worker",
        "services.api.workers.planner_worker",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "nightly-revision-scheduler": {
            "task": "services.api.workers.scheduler_worker.run_nightly_scheduler",
            "schedule": 86400,
        },
        "nightly-plan-rebalancer": {
            "task": "services.api.workers.planner_worker.run_nightly_rebalancer",
            "schedule": 86400,
        },
    },
)


def configure_from_settings():
    """Refresh broker/backend URLs after an environment change."""
    current = get_settings()
    celery_app.conf.broker_url = current.rabbitmq_url
    celery_app.conf.result_backend = current.redis_url
