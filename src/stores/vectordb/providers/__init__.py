from .PGVectorProvider import PGVectorProvider

# D3: pgvector is the supported backend. Qdrant stays for interface parity but
# its client is an optional dependency.
try:  # pragma: no cover
    from .QdrantDBProvider import QdrantDBProvider
except ImportError:  # qdrant-client not installed
    QdrantDBProvider = None  # type: ignore[assignment, misc]

__all__ = ["PGVectorProvider", "QdrantDBProvider"]
