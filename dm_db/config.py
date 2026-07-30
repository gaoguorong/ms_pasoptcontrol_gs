from dataclasses import dataclass
import os


@dataclass(frozen=True)
class DMConfig:
    host: str
    port: int
    user: str
    password: str
    schema: str = ""

    @staticmethod
    def from_env() -> "DMConfig":
        return DMConfig(
            host=os.getenv("DM_HOST", "127.0.0.1"),
            port=int(os.getenv("DM_PORT", "5236")),
            user=os.getenv("DM_USER", "MOSM"),
            password=os.getenv("DM_PASSWORD", "MOSM123456"),
            schema=os.getenv("DM_SCHEMA", "MOSM"),
        )
