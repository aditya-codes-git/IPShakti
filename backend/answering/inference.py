"""Bounded structured inference for the independent answering pipeline."""
import json
from time import monotonic

import httpx

from pydantic import ValidationError

from backend.generation import completion_content, ProviderRefusal
from backend.telemetry import quota_details

SUPER_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"


class InferenceUnavailable(Exception):
    pass


class Inference:
    def __init__(self, settings, *, independent_audit=False, audit_reasoning=False):
        self.settings = settings
        self.independent_audit = independent_audit
        self.audit_reasoning = audit_reasoning
        self.client = httpx.Client()
        self.resume = {}

    def close(self):
        self.client.close()

    def provider_choices(self, phase):
        s = self.settings
        nvidia = ("nvidia", s.nvidia_api_key, s.nvidia_model,
                  "https://integrate.api.nvidia.com/v1/chat/completions")
        groq = ("groq", s.groq_api_key, s.groq_model,
                "https://api.groq.com/openai/v1/chat/completions")
        planner = ("groq", s.groq_language_api_key, s.groq_language_model, groq[3])
        if phase == "audit" and self.independent_audit:
            return groq, nvidia
        return (planner, nvidia) if phase == "plan" else (nvidia, groq)

    def call(self, phase, instruction, data, schema, deadline, records):
        user = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        system = instruction + "\nReturn JSON matching this schema: " + json.dumps(schema.model_json_schema(), separators=(",", ":"))
        for name, key, model, url in self.provider_choices(phase):
            started = monotonic()
            remaining = deadline - started
            if not key or remaining <= 0 or self.resume.get((name, model), 0) > started:
                continue
            record = {"phase": phase, "provider": name, "model": model, "http": None}
            records.append(record)
            payload = {
                "model": model, "temperature": 0, "max_tokens": {"plan": 1600, "draft": 2400, "audit": 1800}[phase],
                "response_format": {"type": "json_schema", "json_schema": {
                    "name": schema.__name__, "schema": schema.model_json_schema(), "strict": False}},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            }
            if name == "nvidia":
                reasoning = phase == "audit" and self.audit_reasoning
                payload["chat_template_kwargs"] = {"enable_thinking": reasoning}
                if reasoning:
                    payload["reasoning_budget"] = 384
                    record["reasoning_budget"] = 384
            else:
                payload["reasoning_effort"] = "medium" if phase == "audit" else "low"
                payload["max_completion_tokens"] = payload.pop("max_tokens")
            try:
                response = self.client.post(url, headers={"Authorization": f"Bearer {key}"}, json=payload,
                                            timeout=httpx.Timeout(min(remaining, 18), connect=min(remaining, 4)))
                record["http"] = response.status_code
                if response.status_code == 429:
                    record["quota"] = quota_details(response)
                    retry_after = response.headers.get("Retry-After", "")
                    self.resume[name, model] = monotonic() + (min(float(retry_after), 120)
                                                               if retry_after.isdecimal() else 10)
                response.raise_for_status()
                body = response.json()
                usage = body.get("usage") or {}
                record["usage"] = {k: usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                                   if type(usage.get(k)) is int}
                choices_body = body.get("choices")
                if isinstance(choices_body, list) and choices_body and isinstance(choices_body[0], dict):
                    reason = choices_body[0].get("finish_reason")
                    if reason in ("stop", "length", "content_filter", "tool_calls"):
                        record["finish_reason"] = reason
                content = completion_content(body)
                return schema.model_validate_json(content)
            except ProviderRefusal:
                record["error"] = "ProviderRefusal"
                break
            except httpx.HTTPStatusError as exc:
                record["error"] = type(exc).__name__
                if exc.response.status_code not in (408, 429, 500, 502, 503, 504):
                    break
            except ValidationError as exc:
                record["error"] = "ValidationError"
                record["validation"] = [{"path": list(e["loc"]), "type": e["type"]}
                                        for e in exc.errors(include_input=False)[:6]]
            except (httpx.RequestError, ValueError) as exc:
                record["error"] = type(exc).__name__
                if isinstance(exc, ValueError):
                    break
            finally:
                record["seconds"] = round(monotonic() - started, 3)
        raise InferenceUnavailable(phase)


class ProofInference(Inference):
    """Keep audit standby separate from the draft path."""

    def provider_choices(self, phase):
        if phase == "plan":
            return super().provider_choices(phase)
        nvidia, groq = super().provider_choices("draft")
        super_model = (nvidia[0], nvidia[1], SUPER_MODEL, nvidia[3])
        return (super_model, groq) if phase == "audit" else (super_model,)

