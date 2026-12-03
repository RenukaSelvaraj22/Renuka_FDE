"""Import every model so Base.metadata is complete (used by init_db and Alembic later)."""
from app.modules.approvals.models import ApprovalDecision  # noqa: F401
from app.modules.audit.models import AuditLog  # noqa: F401
from app.modules.auth.models import User  # noqa: F401
from app.modules.contracts.models import Contract, ContractAccess, Obligation, PurchaseOrder  # noqa: F401
from app.modules.documents.models import DocumentVersion  # noqa: F401
from app.modules.notifications.models import Alert  # noqa: F401
from app.modules.rag.models import DocumentChunk  # noqa: F401
from app.modules.suppliers.models import Supplier  # noqa: F401
from app.modules.workflows.models import WorkflowInstance, WorkflowStage  # noqa: F401
