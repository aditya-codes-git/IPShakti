import json
from time import monotonic
from types import SimpleNamespace

import httpx
import pytest
from pydantic import BaseModel

from backend.answering.inference import InferenceUnavailable, ProofInference


class Result(BaseModel):
    answer: str


@pytest.mark.parametrize(("phase", "primary_status", "expected"), [
    ("plan", 200, ["openai/gpt-oss-20b"]),
    ("draft", 200, ["nvidia/nemotron-3.5-super-vl-120b-a12b"]),
    ("audit", 200, ["nvidia/nemotron-3.5-super-vl-120b-a12b"]),
    ("draft", 503, ["nvidia/nemotron-3.5-super-vl-120b-a12b"]),
    ("audit", 503, ["nvidia/nemotron-3.5-super-vl-120b-a12b", "openai/gpt-oss-120b"]),
])
def test_proof_roles_and_audit_only_standby(phase, primary_status, expected):
    settings = SimpleNamespace(
        nvidia_api_key="nvidia-test", nvidia_model="nvidia/nemotron-3.5-lightning-30b-a3b",
        groq_api_key="groq-test", groq_model="openai/gpt-oss-120b",
        groq_language_api_key="planner-test", groq_language_model="openai/gpt-oss-20b",
    )
    inference = ProofInference(settings)
    attempted = []

    def respond(request):
        attempted.append(json.loads(request.content)["model"])
        if len(attempted) == 1 and primary_status != 200:
            return httpx.Response(primary_status)
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop",
            "message": {"content": '{"answer":"supported"}'}}]})

    inference.close()
    inference.client = httpx.Client(transport=httpx.MockTransport(respond))
    try:
        if phase == "draft" and primary_status != 200:
            with pytest.raises(InferenceUnavailable, match="draft"):
                inference.call(phase, "Test", {}, Result, monotonic() + 5, [])
        else:
            assert inference.call(phase, "Test", {}, Result, monotonic() + 5, []).answer == "supported"
        assert attempted == expected
    finally:
        inference.close()
