# Image Search Demo

English | [한국어](README.ko.md)

Portfolio project that demonstrates a production-style image ingestion and semantic search pipeline using Python, Go, and containerized microservices.

## Demo

[![Demo video of the image search page](https://drive.google.com/thumbnail?id=1BdnHmutD8LjnUgfZLsTDD2WF_3YxxHed&sz=w1280)](https://drive.google.com/file/d/1BdnHmutD8LjnUgfZLsTDD2WF_3YxxHed/view)

▶ [Watch the demo video](https://drive.google.com/file/d/1BdnHmutD8LjnUgfZLsTDD2WF_3YxxHed/view) on Google Drive

## What This Project Shows

- End-to-end backend system design across API, async processing, storage, and search layers
- Practical microservices patterns: service boundaries, shared libraries, and independent scaling concerns
- ML-powered semantic search using vector embeddings and Milvus
- DevOps fundamentals: Docker multi-stage builds, Compose orchestration, and config-driven services

## System Overview

```mermaid
flowchart LR
    subgraph writePath["Write path · async indexing"]
        uploader["Uploader<br/>HTTP client"] -->|"POST /api/v1/ingest"| ingestapi["ingestapi<br/>FastAPI"]
        ingestapi -->|"enqueue object key"| redis[("Redis<br/>Celery broker")]
        redis -->|"consume task"| worker["ingestworker<br/>Celery · SigLIP2 · pHash"]
    end

    subgraph stores["Shared stores"]
        minio[("MinIO<br/>S3 object storage")]
        milvus[("Milvus<br/>HNSW · cosine")]
    end

    subgraph readPath["Read path · synchronous search"]
        browser["Browser<br/>localhost:3000"] --> frontend["frontend<br/>nginx"]
        frontend -->|"/api/v1/image/search"| searchapi["searchapi<br/>FastAPI · SigLIP2"]
        frontend -->|"/images/:image_id"| cdnapi["cdnapi<br/>Go · Gin"]
    end

    ingestapi -->|"stage upload"| minio
    worker -->|"read upload, store image by pHash"| minio
    worker -->|"insert 1152-d vector"| milvus
    searchapi -->|"top-20 ANN"| milvus
    cdnapi -->|"GetObject"| minio

    classDef write stroke:#F5A25D,stroke-width:2px
    classDef read stroke:#64B5F6,stroke-width:2px
    classDef store stroke:#8A97AB,stroke-width:2px
    class uploader,ingestapi,redis,worker write
    class browser,frontend,searchapi,cdnapi read
    class minio,milvus store
    linkStyle 0,1,2,6,7,8 stroke:#F5A25D,stroke-width:2px
    linkStyle 3,4,5,9,10 stroke:#64B5F6,stroke-width:2px
```

Uploads are indexed in the background: `ingestapi` stages the file in MinIO and queues only its key, and `ingestworker` embeds the image, then writes the vector to Milvus and the image to MinIO under its perceptual hash. A search embeds the text query with the same SigLIP2 model, finds the 20 nearest vectors in Milvus, and the browser loads each result through `cdnapi`.

Two core flows drive the platform:

1. Ingestion flow
- `ingestapi` accepts image upload requests
- Jobs are queued through Redis/Celery
- `ingestworker` generates embeddings, stores image objects, and indexes vectors

2. Search flow
- `searchapi` converts text queries to embeddings and retrieves nearest matches from Milvus
- `cdnapi` serves matching image bytes from object storage

## Service Map

| Service | Language | Responsibility |
|---|---|---|
| `ingestapi` | Python (FastAPI) | Validate requests and enqueue ingestion jobs |
| `ingestworker` | Python (Celery) | Process images, generate embeddings, index/search metadata |
| `searchapi` | Python (FastAPI) | Execute text-to-vector semantic search |
| `cdnapi` | Go (Gin) | Serve image content efficiently by image ID |

Supporting infrastructure: Redis (queue), Milvus (vector DB), MinIO (object storage), Traefik (gateway/proxy).

## Technology Stack

- Backend: Python (FastAPI, Celery), Go (Gin)
- ML/Search: SigLIP2 embeddings via open_clip (PyTorch), Milvus
- Storage: MinIO (S3-compatible)
- Messaging: Redis
- Infra: Docker, Docker Compose, Traefik

## Local Run (Docker)

Run these from the repository root. Building `cdnapi` regenerates its Swagger docs, so Go must be installed (the dev container has it).

1. Create the Docker network and volumes:
- `make docker-init`
2. Build the images:
- NVIDIA GPU: `make docker-build`
- CPU only: `make docker-build-cpu` (on Apple Silicon, add `CPU_PLATFORM=linux/arm64` to build native images instead of emulated amd64 ones)
3. Start the stack:
- NVIDIA GPU: `make docker-compose-up`
- CPU only: `make docker-compose-up-cpu`

The first build downloads the SigLIP2 model weights into the `ingestworker` and `searchapi` images, so it takes a while.

Default local endpoints:

- Frontend: `http://localhost:3000`
- Ingest API: `http://localhost:8000`
- Search API: `http://localhost:8001`
- CDN API: `http://localhost:8002`

## Sample Data

The repository ships no images. To try search locally, index a small sample once the stack is running:

```bash
docker compose -f docker-compose.yml -f docker-compose.cpu.yml run --rm --no-deps \
    ingestworker python ingestworker/main.py --init --download-sample
```

For the GPU images, leave out `-f docker-compose.cpu.yml`. This downloads the sample set from the [Milvus image search tutorial](https://milvus.io/docs/image_similarity_search.md) (126 MB, checksum-verified), extracts its 1,000 training images (10 for each of 100 classes) into `data/train/` inside the container, then embeds and indexes them. Without `--download-sample`, `--init` indexes whatever `.JPEG` files are already in `data/train/`. Note that `--init` recreates the Milvus collection, replacing any existing index.

**Terms.** The sample images are a subset of [ImageNet](https://image-net.org/) (Deng et al., 2009), distributed by the Milvus project for its tutorials. Copyright in the images remains with their original owners, and this project does not redistribute them. Use them only for non-commercial research and education under [ImageNet's terms of access](https://image-net.org/download.php), and do not expose an instance serving these images publicly.

## Why This Is Useful In A Portfolio

- Demonstrates clean layered architecture (`api/handler -> service -> repo`)
- Shows cross-language service development (Python + Go) in one system
- Reflects practical trade-offs of distributed systems (async workflows, storage/search separation)
- Highlights reproducible local environments and deployment-ready containerization

## Contact

Phillip Chae
- LinkedIn: https://www.linkedin.com/in/phillip-chae-13b1651b1/
- GitHub: https://github.com/phillip-chae
- Email: msc694@nyu.edu

This project is intended as a technical portfolio demonstration and is not production-ready.
