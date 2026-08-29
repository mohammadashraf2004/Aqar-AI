"""Domain enumerations.

Values are lowercase strings and map 1:1 to Postgres native ENUM types.
Keep these stable — changing a value is a data migration.
"""
from __future__ import annotations

from enum import Enum


class StrEnum(str, Enum):
    def __str__(self) -> str:  # so f-strings / logs show the value, not "Class.NAME"
        return self.value


class UserRole(StrEnum):
    USER = "user"
    DEVELOPER_ADMIN = "developer_admin"
    DEVELOPER_SALES = "developer_sales"
    PLATFORM_ADMIN = "platform_admin"


class Language(StrEnum):
    AR = "ar"
    EN = "en"


class ProjectStatus(StrEnum):
    PLANNING = "planning"
    UNDER_CONSTRUCTION = "under_construction"
    PARTIALLY_DELIVERED = "partially_delivered"
    DELIVERED = "delivered"
    ON_HOLD = "on_hold"


class PhaseStatus(StrEnum):
    PLANNING = "planning"
    UNDER_CONSTRUCTION = "under_construction"
    DELIVERED = "delivered"
    ON_HOLD = "on_hold"


class PropertyType(StrEnum):
    APARTMENT = "apartment"
    DUPLEX = "duplex"
    PENTHOUSE = "penthouse"
    STUDIO = "studio"
    VILLA = "villa"
    TOWNHOUSE = "townhouse"
    TWINHOUSE = "twinhouse"
    CHALET = "chalet"
    CABIN = "cabin"
    OFFICE = "office"
    RETAIL = "retail"
    CLINIC = "clinic"
    LAND = "land"


class UnitStatus(StrEnum):
    AVAILABLE = "available"
    RESERVED = "reserved"
    SOLD = "sold"
    UNAVAILABLE = "unavailable"
    HIDDEN = "hidden"

    @classmethod
    def recommendable(cls) -> set[UnitStatus]:
        return {cls.AVAILABLE}

    @classmethod
    def publicly_visible(cls) -> set[UnitStatus]:
        """Statuses a non-owner may see (security spec §13, §66).

        ``HIDDEN`` is a developer's explicit "do not show this" and is
        commercially sensitive — a unit pulled from sale, mispriced, or held for
        a specific buyer. Reserved and sold units stay visible because the
        catalog reports them as unavailable, which is useful market signal;
        hidden ones are not the public's business at all.
        """
        return {cls.AVAILABLE, cls.RESERVED, cls.SOLD, cls.UNAVAILABLE}


class Finishing(StrEnum):
    NONE = "none"
    CORE_AND_SHELL = "core_and_shell"
    SEMI_FINISHED = "semi_finished"
    FULLY_FINISHED = "fully_finished"
    FURNISHED = "furnished"


class InstallmentFrequency(StrEnum):
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    SEMI_ANNUAL = "semi_annual"
    ANNUAL = "annual"
    CUSTOM = "custom"

    @property
    def months(self) -> int | None:
        return {
            "monthly": 1,
            "quarterly": 3,
            "semi_annual": 6,
            "annual": 12,
        }.get(self.value)


class VerificationSource(StrEnum):
    DEVELOPER_DASHBOARD = "developer_dashboard"
    DEVELOPER_API = "developer_api"
    EXCEL_UPLOAD = "excel_upload"
    MANUAL_ADMIN = "manual_admin"
    OTHER = "other"


class VisualizationStatus(StrEnum):
    AVAILABLE = "available"
    PROCESSING = "processing"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


class ModelFormat(StrEnum):
    GLB = "glb"
    GLTF = "gltf"


class DocumentType(StrEnum):
    BROCHURE = "brochure"
    FAQ = "faq"
    POLICY = "policy"
    SPEC = "spec"
    CONTRACT = "contract"
    AMENITY = "amenity"
    PRICE_LIST = "price_list"
    MAINTENANCE = "maintenance"
    DELIVERY = "delivery"
    OTHER = "other"


class DocumentStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    INDEXED = "indexed"
    FAILED = "failed"


class LeadPurpose(StrEnum):
    PERSONAL_RESIDENCE = "personal_residence"
    INVESTMENT = "investment"
    VACATION_HOME = "vacation_home"
    RESALE = "resale"


class LeadStatus(StrEnum):
    NEW = "new"
    QUALIFIED = "qualified"
    CONTACTED = "contacted"
    VIEWING_SCHEDULED = "viewing_scheduled"
    NEGOTIATING = "negotiating"
    WON = "won"
    LOST = "lost"


class ViewingStatus(StrEnum):
    REQUESTED = "requested"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class ConversationChannel(StrEnum):
    TEXT = "text"
    VOICE = "voice"


class DocumentVisibility(StrEnum):
    """Who a RAG document (and therefore its chunks) may be retrieved for.

    Enforced in the retrieval layer *before* results are returned — never by
    the LLM (security spec §28–29).
    """

    PUBLIC = "public"    # any caller, including anonymous chat users
    TENANT = "tenant"    # only members of the owning developer, and platform admins
    PRIVATE = "private"  # only platform admins / explicit direct access


class AuditResult(StrEnum):
    SUCCESS = "success"
    DENIED = "denied"
    FAILURE = "failure"


class VoiceSessionStatus(StrEnum):
    ACTIVE = "active"
    ENDED = "ended"
    EXPIRED = "expired"
    TERMINATED = "terminated"


class AssetType(StrEnum):
    FILE = "file"
