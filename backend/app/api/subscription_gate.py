from fastapi import HTTPException, status

from app.domain.models import Tenant
from app.domain.subscription_policy import subscription_is_read_only


def assert_tenant_can_write(tenant: Tenant) -> None:
    """Soft degradation: restricted subscription blocks mutations, reads still work."""
    if subscription_is_read_only(tenant.subscription_status):
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="subscription inactive; renew to change data",
        )
