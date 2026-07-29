import importlib


def test_celery_reads_broker_and_backend_from_settings(monkeypatch):
    from services.api import config
    from services.api.workers import celery_app as celery_module

    monkeypatch.setenv("RABBITMQ_URL", "amqp://custom-broker/vidyai")
    monkeypatch.setenv("REDIS_URL", "redis://custom-redis:6380/2")
    config.get_settings.cache_clear()

    reloaded = importlib.reload(celery_module)

    assert reloaded.celery_app.conf.broker_url == "amqp://custom-broker/vidyai"
    assert reloaded.celery_app.conf.result_backend == "redis://custom-redis:6380/2"
