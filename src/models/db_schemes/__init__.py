"""Aggregate import point for every ORM model + the shared ``Base``.

Importing this module registers all tables on ``Base.metadata`` — Alembic's
``env.py`` and the test bootstrap both rely on that.
"""
from __future__ import annotations

from database.base import Base
from models.db_schemes.audit import AuditLog, RevokedToken, VoiceSession
from models.db_schemes.conversation import Conversation
from models.db_schemes.developer import Developer
from models.db_schemes.document import Document
from models.db_schemes.invitation import DeveloperInvitation
from models.db_schemes.knowledge import Asset, DataChunk, KnowledgeBase, RetrievedDocument
from models.db_schemes.lead import Lead, SavedUnit, Viewing
from models.db_schemes.payment_plan import PaymentPlan
from models.db_schemes.project import Phase, Project
from models.db_schemes.unit import Unit, UnitVisualization
from models.db_schemes.user import DeveloperMember, User

# Back-compat: legacy modules import ``Project`` meaning the RAG namespace.
# That table is now ``KnowledgeBase``. Keep the old name resolvable until the
# legacy RAG code is retired in Phase 6.
LegacyProject = KnowledgeBase

__all__ = [
    "Base",
    "AuditLog",
    "RevokedToken",
    "VoiceSession",
    "Conversation",
    "Developer",
    "Document",
    "DeveloperInvitation",
    "KnowledgeBase",
    "Asset",
    "DataChunk",
    "RetrievedDocument",
    "Lead",
    "SavedUnit",
    "Viewing",
    "PaymentPlan",
    "Phase",
    "Project",
    "Unit",
    "UnitVisualization",
    "DeveloperMember",
    "User",
    "LegacyProject",
]
