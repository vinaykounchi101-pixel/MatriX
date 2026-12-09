"""Central model registration for SQLAlchemy Base.metadata and Alembic migrations."""

from backend.modules.audit.adapters.models import AuditEventModel
from backend.modules.crm.adapters.models import (
    AccountContactModel,
    AccountModel,
    ContactModel,
    CrmDuplicateRuleModel,
    CustomFieldDefinitionModel,
    CustomFieldValueModel,
    LeadModel,
    OpportunityModel,
    PipelineModel,
    PipelineStageModel,
)
from backend.modules.identity_access.adapters.models import RefreshTokenModel, UserModel
from backend.modules.organization.adapters.models import (
    OrganizationMembershipModel,
    OrganizationModel,
    TeamMembershipModel,
    TeamModel,
)

__all__ = [
    "AccountContactModel",
    "AccountModel",
    "AuditEventModel",
    "ContactModel",
    "CrmDuplicateRuleModel",
    "CustomFieldDefinitionModel",
    "CustomFieldValueModel",
    "LeadModel",
    "OpportunityModel",
    "OrganizationMembershipModel",
    "OrganizationModel",
    "PipelineModel",
    "PipelineStageModel",
    "RefreshTokenModel",
    "TeamMembershipModel",
    "TeamModel",
    "UserModel",
]
