"""Opt-in download of the sample images from Milvus's image search tutorial.

The images are not part of this repository. They are fetched from the Milvus
project's GitHub release onto the developer's machine only when explicitly
requested, and data/ is excluded from git and Docker builds so they are never
redistributed with the project.
"""
import hashlib
import urllib.request
import zipfile
from pathlib import Path

from shared.logger import get_logger

logger = get_logger(__name__)

# From https://milvus.io/docs/image_similarity_search.md: a subset of ImageNet,
# 10 images for each of 100 classes under train/<class>/*.JPEG
SAMPLE_URL = "https://github.com/milvus-io/pymilvus-assets/releases/download/imagedata/reverse_image_search.zip"
SAMPLE_SHA256 = "736813a3307070aae31c41fee6fad93fd4a86b2dcee012754f2c4b7cdb8b9464"
SAMPLE_NAME = "reverse_image_search"

NOTICE = """
Downloading the sample images from Milvus's image search tutorial
(https://milvus.io/docs/image_similarity_search.md).

They are a subset of ImageNet. Milvus's assets repository is MIT-licensed, but
that licence does not extend to the photos, which Milvus does not own: their
copyright stays with the original owners. Use them only for non-commercial
research and education, under ImageNet's terms of access
(https://image-net.org/download.php). Do not commit, re-host or publicly serve
these images.
"""

_CHUNK = 1 << 20  # 1 MiB


def ensure_sample_images(data_dir: Path) -> Path:
    """Download the sample set and extract its training images to data_dir/train.

    Skips the download if a previous run completed. Returns the train directory.
    """
    train_dir = data_dir / "train"
    complete = data_dir / f".{SAMPLE_NAME}-complete"
    if complete.exists():
        logger.info(f"sample images already present at {train_dir}")
        return train_dir

    logger.warning(NOTICE)
    data_dir.mkdir(parents=True, exist_ok=True)
    archive = data_dir / f"{SAMPLE_NAME}.zip"

    logger.info(f"downloading {SAMPLE_URL}")
    digest = hashlib.sha256()
    with urllib.request.urlopen(SAMPLE_URL) as resp, open(archive, "wb") as out:
        total = int(resp.headers.get("Content-Length", 0))
        done, next_report = 0, 10
        while chunk := resp.read(_CHUNK):
            out.write(chunk)
            digest.update(chunk)
            done += len(chunk)
            if total and done * 100 // total >= next_report:
                logger.info(f"downloaded {done * 100 // total}% of {total >> 20} MiB")
                next_report += 10

    if digest.hexdigest() != SAMPLE_SHA256:
        archive.unlink()
        raise RuntimeError(
            f"checksum mismatch for {SAMPLE_URL} (expected {SAMPLE_SHA256}, "
            f"got {digest.hexdigest()}); the file may have changed upstream"
        )

    # Only the training images are indexed; skip test/, object/, exception/ and the CSV
    with zipfile.ZipFile(archive) as zf:
        members = [m for m in zf.namelist() if m.startswith("train/") and m.endswith(".JPEG")]
        zf.extractall(data_dir, members=members)  # zipfile strips absolute and ".." paths
    archive.unlink()
    complete.touch()
    logger.info(f"extracted {len(members)} images to {train_dir}")

    return train_dir
