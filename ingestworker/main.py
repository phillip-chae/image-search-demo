from celery import Celery
from celery.signals import worker_process_init
import logging
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from ingestworker.config import service_name, cfg
from ingestworker.container import Container
from ingestworker.task import QUEUE, task_routes

logger = logging.getLogger(__name__)

app = Celery(
    service_name,
    broker=cfg.redis.url,
    backend=cfg.redis.url,
    include = [
        "ingestworker.task.ingest",
    ]
)

# Tasks are routed to QUEUE, so the worker must consume QUEUE rather than Celery's
# default "celery" queue, or queued ingest tasks are never picked up.
app.conf.update(task_routes = task_routes, task_default_queue = QUEUE)

container = Container()
container.wire(packages=[
    "ingestworker.task",
    "ingestworker.service",
])

@worker_process_init.connect
def init_svcs(**kwargs):
    """Initialize services in worker process. Before task execution."""
    logger.info("preloading services in worker process")
    _ = container.ingest_service()
    logger.info("services preloaded successfully")


def init(download_sample: bool = False):
    from ingestworker import project_root
    from shared.model.index import INDEX_BUCKET
    from shared.storage.s3 import S3
    from ingestworker.repo.image import ImageRepository

    # Fetch sample images first: a failed download must not reset the index below
    image_dir = project_root / "data" / "train"
    if download_sample:
        from ingestworker.sample_data import ensure_sample_images
        ensure_sample_images(image_dir.parent)
    if not image_dir.is_dir():
        logger.warning(f"no images at {image_dir}; pass --download-sample to fetch the Milvus sample set")

    # Initialize storage
    s3 = S3(cfg.s3)
    if not s3.check_connection(INDEX_BUCKET):
        s3.create_bucket(INDEX_BUCKET)

    # Initialize dbs
    ImageRepository.init(cfg.milvus_db)

    # Add sample data ingestion
    svc = container.ingest_service()
    for img_path in image_dir.rglob("*.JPEG"):
        logger.info(f"pre-ingesting sample image: {img_path}")
        svc.ingest(img_path, img_path.name)

if __name__ == "__main__":
    import sys
    from argparse import ArgumentParser
    parser = ArgumentParser(description="Ingest Worker")
    parser.add_argument("--init", action="store_true", help="Pre-ingest sample data and exit")
    parser.add_argument(
        "--download-sample", action="store_true",
        help="With --init: download Milvus's tutorial sample images (non-commercial use only, see README) into data/train",
    )
    args = parser.parse_args()
    if args.init:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        init(download_sample=args.download_sample)
    print("Exiting ingest worker. Do not start it directly; use 'celery -A ingestworker.main worker --loglevel=info'")
    sys.exit(0)