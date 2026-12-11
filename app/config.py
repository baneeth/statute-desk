"""Configuration loader for the legal research assistant."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.yaml"


@dataclass(frozen=True)
class LLMConfig:
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    model: str = "gpt-4o-mini"
    temperature: float = 0.0
    timeout_seconds: int = 300
    max_prompt_tokens: int = 6000
    max_section_chars: int = 1500
    max_output_tokens: int = 512
    extractive_answers: bool = True


@dataclass(frozen=True)
class EmbeddingConfig:
    model_name: str = "BAAI/bge-small-en-v1.5"


@dataclass(frozen=True)
class DatabaseConfig:
    path: str = "data/legal.db"


@dataclass(frozen=True)
class CorpusConfig:
    dir: str = "corpus"


@dataclass(frozen=True)
class AuthConfig:
    enabled: bool = True
    secure_cookie: bool = False


@dataclass(frozen=True)
class RerankerConfig:
    enabled: bool = False
    model_name: str = "cross-encoder/ms-marco-MiniLM-L6-v2"


@dataclass(frozen=True)
class RetrievalConfig:
    top_k_chunks: int = 20
    top_k_per_act: int = 4
    top_k_sections: int = 8
    max_context_sections: int = 10
    min_dense_score: float = 0.50
    min_fused_score: float = 0.018


@dataclass(frozen=True)
class AppConfig:
    llm: LLMConfig = field(default_factory=LLMConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    corpus: CorpusConfig = field(default_factory=CorpusConfig)
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    auth: AuthConfig = field(default_factory=AuthConfig)
    reranker: RerankerConfig = field(default_factory=RerankerConfig)

    def resolve_path(self, rel_or_abs: str) -> Path:
        p = Path(rel_or_abs)
        return p if p.is_absolute() else PROJECT_ROOT / p


def _dict_to_dataclass(cls: type, data: dict[str, Any] | None) -> Any:
    if not data:
        return cls()
    valid_keys = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
    filtered = {k: v for k, v in data.items() if k in valid_keys}
    return cls(**filtered)


def load_config(config_path: str | Path | None = None) -> AppConfig:
    """Load application configuration from config.yaml if present, else defaults."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.exists():
        return AppConfig()

    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cfg = AppConfig(
        llm=_dict_to_dataclass(LLMConfig, raw.get("llm")),
        embedding=_dict_to_dataclass(EmbeddingConfig, raw.get("embedding")),
        database=_dict_to_dataclass(DatabaseConfig, raw.get("database")),
        corpus=_dict_to_dataclass(CorpusConfig, raw.get("corpus")),
        retrieval=_dict_to_dataclass(RetrievalConfig, raw.get("retrieval")),
        auth=_dict_to_dataclass(AuthConfig, raw.get("auth")),
        reranker=_dict_to_dataclass(RerankerConfig, raw.get("reranker")),
    )
    if not cfg.llm.base_url.startswith(("http://", "https://")) or not cfg.llm.model.strip():
        raise ValueError("Set a valid HTTP(S) LLM endpoint and non-empty model in config.yaml.")
    if not 1 <= cfg.llm.timeout_seconds <= 3600 or not 1 <= cfg.llm.max_output_tokens <= 8192:
        raise ValueError("LLM timeout must be 1–3600 seconds; max_output_tokens must be 1–8192.")
    if cfg.llm.max_prompt_tokens < 600 or cfg.llm.max_section_chars < 200:
        raise ValueError("Use max_prompt_tokens >= 600 and max_section_chars >= 200.")
    return cfg
