from pathlib import Path
from pydantic import Field

from shared.config import BaseConfig, S3Config, RedisConfig

service_name = "ingestapi"
conf_path = Path(__file__).parent.parent.parent / "conf" / f"{service_name}.yaml"

class Config(BaseConfig):
    redis: RedisConfig = Field(default_factory=RedisConfig)
    # Named s3 so it reads the S3 section of conf/ingestapi.yaml and the S3__* env vars
    s3: S3Config = Field(default_factory=S3Config)