from functools import lru_cache
from pathlib import Path
from typing import Literal
import os
from urllib.parse import urlparse

from pydantic import Field, PrivateAttr, model_validator

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]
STAGING_DEVELOPMENT_RELEASE = 'archive-development'


class Settings(BaseSettings):
    # Process-local capacity signals. Only monotonic deadlines, never requests or keys.
    _provider_resume: dict = PrivateAttr(default_factory=dict)
    model_config = SettingsConfigDict(env_file=os.environ.get('IPShakti_ENV_FILE', ROOT / '.env'), extra='ignore', hide_input_in_errors=True)
    app_env: Literal['production', 'development', 'staging'] = 'production'
    staging_project_ref: str = ''
    staging_require_access_code: bool = True
    staging_answer_rebuild: bool = False
    production_answer_proof: bool = False
    production_public_archive: bool = False
    staging_access_token: str = ''
    staging_local_http: bool = False
    feature_voice_input: bool = True
    feature_tts: bool = True
    feature_label_review: bool = True
    feature_fact_suggestions: bool = True
    exact_lookup_without_embedding: bool = True
    knowledge_enabled: bool = False
    knowledge_channel: str = Field(default='',pattern=r'^(?:[a-z][a-z0-9_-]{0,47})?$')
    retrieval_policy: Literal['baseline', 'issues_v1'] = 'baseline'
    knowledge_extra_release: str = ''
    knowledge_admin_user_ids: str = ''
    knowledge_legal_reviewer_user_ids: str = ''
    database_url: str = ''
    supabase_url: str = ''
    supabase_publishable_key: str = ''
    gemini_api_key: str = ''
    gemini_model: str = 'gemini-3.1-flash-lite'
    groq_api_key: str = ''
    groq_language_api_key: str = ''
    groq_language_model: str = 'openai/gpt-oss-20b'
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

    @model_validator(mode='after')
    def isolated_staging(self):
        if self.production_public_archive and not self.production_answer_proof:
            raise ValueError('The public archive requires the production proof pipeline.')
        if self.knowledge_channel and not self.knowledge_enabled:
            raise ValueError('A reviewed channel requires knowledge eligibility checks.')
        if self.production_answer_proof and (
                self.app_env != 'production' or not self.knowledge_enabled or not self.database_url
                or self.embedding_backend != 'cloudflare' or not self.groq_language_api_key
                or not self.nvidia_api_key):
            raise ValueError('Production proof requires the eligible corpus, Cloudflare, and both inference providers.')
        if self.app_env != 'staging':
            if self.staging_answer_rebuild:
                raise ValueError('The development answer pipeline can only run in isolated staging.')
            return self
        ref = self.staging_project_ref
        db = urlparse(self.database_url)
        if (not ref or ref == 'xommarllszldagpeeija' or
                db.scheme not in ('postgres', 'postgresql') or
                self.supabase_url.rstrip('/') != f'https://{ref}.supabase.co' or
                not (db.hostname == f'db.{ref}.supabase.co' or
                     (db.hostname or '').endswith('.pooler.supabase.com') and db.username == f'postgres.{ref}')):
            raise ValueError('Staging requires an isolated Supabase project and database.')
        if self.staging_require_access_code and len(self.staging_access_token) < 32:
            raise ValueError('The staging access code must contain at least 32 characters when required.')
        return self

    @property
    def answer_corpus_release(self):
        return STAGING_DEVELOPMENT_RELEASE if self.staging_answer_rebuild else self.corpus_release


@lru_cache
def get_settings() -> Settings:
    return Settings()
