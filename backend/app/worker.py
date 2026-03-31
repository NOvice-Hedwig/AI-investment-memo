import os

from rq import SimpleWorker, Worker

from app.services.queue import get_queue

from app.core.config import settings

def main() -> None:
    queue = get_queue()
    worker_cls = SimpleWorker if os.name == "nt" else Worker
    worker = worker_cls([queue], connection=queue.connection)
    worker.work()
    print(f"[worker redis] {settings.redis_url}")



if __name__ == "__main__":
    main()
