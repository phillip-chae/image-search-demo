# Image Search Demo

[English](README.md) | 한국어

Python, Go, 컨테이너 기반 마이크로서비스로 프로덕션 수준의 이미지 수집(ingestion)과 시맨틱 검색 파이프라인을 구현한 포트폴리오 프로젝트입니다.

## 데모

[![이미지 검색 페이지 데모 영상](https://drive.google.com/thumbnail?id=1BdnHmutD8LjnUgfZLsTDD2WF_3YxxHed&sz=w1280)](https://drive.google.com/file/d/1BdnHmutD8LjnUgfZLsTDD2WF_3YxxHed/view)

▶ Google Drive에서 [데모 영상 보기](https://drive.google.com/file/d/1BdnHmutD8LjnUgfZLsTDD2WF_3YxxHed/view)

## 이 프로젝트가 보여주는 것

- API, 비동기 처리, 스토리지, 검색 계층을 아우르는 엔드투엔드 백엔드 시스템 설계
- 실용적인 마이크로서비스 패턴: 서비스 경계, 공유 라이브러리, 서비스별 독립 확장
- 벡터 임베딩과 Milvus를 활용한 ML 기반 시맨틱 검색
- DevOps 기본기: Docker 멀티 스테이지 빌드, Compose 오케스트레이션, 설정 기반 서비스

## 시스템 개요

```mermaid
flowchart LR
    subgraph writePath["쓰기 경로 · 비동기 인덱싱"]
        uploader["업로더<br/>HTTP 클라이언트"] -->|"POST /api/v1/ingest"| ingestapi["ingestapi<br/>FastAPI"]
        ingestapi -->|"오브젝트 키 큐 등록"| redis[("Redis<br/>Celery 브로커")]
        redis -->|"작업 수신"| worker["ingestworker<br/>Celery · SigLIP2 · pHash"]
    end

    subgraph stores["공유 저장소"]
        minio[("MinIO<br/>S3 오브젝트 스토리지")]
        milvus[("Milvus<br/>HNSW · 코사인")]
    end

    subgraph readPath["읽기 경로 · 동기 검색"]
        browser["브라우저<br/>localhost:3000"] --> frontend["frontend<br/>nginx"]
        frontend -->|"/api/v1/image/search"| searchapi["searchapi<br/>FastAPI · SigLIP2"]
        frontend -->|"/images/:image_id"| cdnapi["cdnapi<br/>Go · Gin"]
    end

    ingestapi -->|"업로드 임시 저장"| minio
    worker -->|"업로드 읽기 · pHash 키로 이미지 저장"| minio
    worker -->|"1152차원 벡터 저장"| milvus
    searchapi -->|"ANN 상위 20개"| milvus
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

업로드된 이미지는 백그라운드에서 인덱싱됩니다. `ingestapi`는 파일을 MinIO에 임시 저장하고 큐에는 오브젝트 키만 넣으며, `ingestworker`가 이미지를 임베딩한 뒤 벡터는 Milvus에, 이미지는 지각 해시(pHash)를 키로 MinIO에 저장합니다. 검색 시에는 같은 SigLIP2 모델로 텍스트 쿼리를 임베딩해 Milvus에서 가장 가까운 벡터 20개를 찾고, 브라우저는 각 결과 이미지를 `cdnapi`를 통해 불러옵니다.

플랫폼은 두 가지 핵심 흐름으로 동작합니다.

1. 수집(Ingestion) 흐름
- `ingestapi`가 이미지 업로드 요청을 받습니다
- 작업은 Redis/Celery를 통해 큐에 등록됩니다
- `ingestworker`가 임베딩을 생성하고, 이미지 객체를 저장하고, 벡터를 인덱싱합니다

2. 검색 흐름
- `searchapi`가 텍스트 쿼리를 임베딩으로 변환해 Milvus에서 가장 가까운 결과를 찾습니다
- `cdnapi`가 오브젝트 스토리지에서 해당 이미지 바이트를 서빙합니다

## 서비스 구성

| 서비스 | 언어 | 역할 |
|---|---|---|
| `ingestapi` | Python (FastAPI) | 요청 검증 및 수집 작업 큐 등록 |
| `ingestworker` | Python (Celery) | 이미지 처리, 임베딩 생성, 메타데이터 인덱싱/검색 |
| `searchapi` | Python (FastAPI) | 텍스트-벡터 시맨틱 검색 실행 |
| `cdnapi` | Go (Gin) | 이미지 ID로 이미지 콘텐츠를 효율적으로 서빙 |

지원 인프라: Redis(큐), Milvus(벡터 DB), MinIO(오브젝트 스토리지), Traefik(게이트웨이/프록시).

## 기술 스택

- 백엔드: Python (FastAPI, Celery), Go (Gin)
- ML/검색: SigLIP2 임베딩(open_clip, PyTorch), Milvus
- 스토리지: MinIO (S3 호환)
- 메시징: Redis
- 인프라: Docker, Docker Compose, Traefik

## 로컬 실행 (Docker)

저장소 루트에서 실행하세요. `cdnapi`를 빌드할 때 Swagger 문서를 다시 생성하므로 Go가 필요합니다(dev container에는 설치되어 있습니다).

1. Docker 네트워크와 볼륨 생성:
- `make docker-init`
2. 이미지 빌드:
- NVIDIA GPU: `make docker-build`
- CPU 전용: `make docker-build-cpu` (Apple Silicon에서는 `CPU_PLATFORM=linux/arm64`를 붙이면 에뮬레이션되는 amd64 이미지 대신 네이티브 이미지를 빌드합니다)
3. 스택 실행:
- NVIDIA GPU: `make docker-compose-up`
- CPU 전용: `make docker-compose-up-cpu`

첫 빌드에서는 SigLIP2 모델 가중치를 `ingestworker`와 `searchapi` 이미지에 내려받기 때문에 시간이 걸립니다.

기본 로컬 엔드포인트:

- 프론트엔드: `http://localhost:3000`
- Ingest API: `http://localhost:8000`
- Search API: `http://localhost:8001`
- CDN API: `http://localhost:8002`

## 샘플 데이터

이 저장소에는 이미지가 포함되어 있지 않습니다. 로컬에서 검색을 시험해 보려면 스택이 실행 중인 상태에서 작은 샘플을 인덱싱하세요.

```bash
docker compose -f docker-compose.yml -f docker-compose.cpu.yml run --rm --no-deps \
    ingestworker python ingestworker/main.py --init --download-sample
```

GPU 이미지를 쓴다면 `-f docker-compose.cpu.yml`을 빼세요. 이 명령은 [Milvus 이미지 검색 튜토리얼](https://milvus.io/docs/image_similarity_search.md)의 샘플 세트(126 MB, 체크섬 검증)를 내려받아 학습용 이미지 1,000장(100개 클래스, 클래스당 10장)을 컨테이너 안의 `data/train/`에 풀고, 임베딩해 인덱싱합니다. `--download-sample` 없이 `--init`만 실행하면 `data/train/`에 이미 있는 `.JPEG` 파일을 인덱싱합니다. `--init`은 Milvus 컬렉션을 새로 만들기 때문에 기존 인덱스가 교체된다는 점에 유의하세요.

**이용 조건.** 샘플 이미지는 Milvus 프로젝트가 튜토리얼용으로 배포하는 [ImageNet](https://image-net.org/)(Deng et al., 2009)의 일부입니다. 이미지의 저작권은 원저작자에게 있으며, 이 프로젝트는 이미지를 재배포하지 않습니다. [ImageNet 이용 약관](https://image-net.org/download.php)에 따라 비상업적 연구와 교육 목적으로만 사용하고, 이 이미지를 서빙하는 인스턴스를 공개적으로 노출하지 마세요.

## 포트폴리오로서의 의미

- 깔끔한 계층형 아키텍처(`api/handler -> service -> repo`)를 보여줍니다
- 하나의 시스템 안에서 여러 언어(Python + Go)로 서비스를 개발한 경험을 보여줍니다
- 분산 시스템의 현실적인 트레이드오프(비동기 워크플로, 스토리지와 검색의 분리)를 반영합니다
- 재현 가능한 로컬 환경과 배포 가능한 컨테이너화를 강조합니다

## 연락처

Phillip Chae
- LinkedIn: https://www.linkedin.com/in/phillip-chae-13b1651b1/
- GitHub: https://github.com/phillip-chae
- Email: msc694@nyu.edu

이 프로젝트는 기술 포트폴리오 시연용이며 프로덕션 환경을 위한 것이 아닙니다.
