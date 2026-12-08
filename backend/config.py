from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / '.env', extra='ignore')
    database_url: str = ''
    supabase_url: str = ''
    supabase_publishable_key: str = ''
    gemini_api_key: str = ''
    gemini_model: str = 'gemini-3.1-flash-lite'
    groq_api_key: str = ''
    groq_model: str = 'openai/gpt-oss-120b'
    nvidia_api_key: str = ''
    nvidia_model: str = 'nvidia/nemotron-3.5-lightning-30b-a3b'
    speech_model: str = 'whisper-large-v3-turbo'
    vision_model: str = 'qwen/qwen3.8-27b'
    facts_model: str = 'openai/gpt-oss-20b'
    tts_model: str = 'canopylabs/orpheus-v1-english'
    tts_voice: str = 'troy'
    embedding_model: str = 'BAAI/bge-m3'
    embedding_backend: Literal['local', 'gemini', 'lexical', 'cloudflare'] = 'local'
    cloudflare_account_id: str = ''
    cloudflare_api_token: str = ''
    embedding_revision: str = ''
    model_cache_dir: str = str(ROOT / 'data' / 'models')
    corpus_release: str = 'ipshakti-poc-2026-12-03'
    port: int = 8000


@lru_cache
def get_settings() -> Settings:
    return Settings()
