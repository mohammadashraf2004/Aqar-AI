"""Deterministic, key-free stand-ins for the LLM/embedding clients."""
from __future__ import annotations

import math
import zlib


class FakeEmbedding:
    embedding_size = 256

    def set_embedding_model(self, *a, **k):
        pass

    def embed_text(self, text, document_type=None):
        items = [text] if isinstance(text, str) else list(text)
        return [self._vec(t) for t in items]

    def _vec(self, t: str):
        v = [0.0] * self.embedding_size
        for tok in str(t).lower().split():
            v[zlib.adler32(tok.encode()) % self.embedding_size] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]


class _Sys:
    value = "system"


class FakeGeneration:
    class enums:  # noqa: N801
        SYSTEM = _Sys

    generation_model_id = "fake"

    def set_generation_model(self, *a, **k):
        pass

    def process_text(self, t):
        return str(t)[:800]

    def construct_prompt(self, prompt, role):
        return {"role": role, "content": prompt}

    def generate_text(self, prompt, chat_history=None, **k):
        return "GROUNDED :: " + str(prompt)[:60]
