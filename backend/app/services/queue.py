from rq import Queue

from app.core.config import settings
from app.services.cache import get_redis_connection


def get_queue() -> Queue:
    return Queue(settings.queue_name, connection=get_redis_connection(), default_timeout=600)
