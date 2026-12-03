from datetime import UTC, datetime, timedelta

from app.domain.models import Tenant
from app.domain.services.subscription_banner import subscription_web_banner
from app.domain.subscription_policy import GRACE, INTRO_ACTIVE


def test_banner_grace() -> None:
    tenant = Tenant(
        public_id="x",
        name="t",
        subscription_status=GRACE,
    )
    banner = subscription_web_banner(tenant)
    assert banner is not None
    assert banner["level"] == "warning"


def test_banner_t1_no_card() -> None:
    tenant = Tenant(
        public_id="x",
        name="t",
        subscription_status=INTRO_ACTIVE,
        current_period_end=datetime.now(UTC) + timedelta(hours=12),
        autopay_enabled=False,
        yookassa_payment_method_id=None,
    )
    banner = subscription_web_banner(tenant)
    assert banner is not None
    assert "Завтра" in banner["text"]