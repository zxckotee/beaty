from app.domain.subscription_policy import (
    clients_may_book,
    subscription_is_read_only,
)


def test_read_only_restricted_and_legacy_expired() -> None:
    assert subscription_is_read_only("restricted")
    assert subscription_is_read_only("suspended")
    assert subscription_is_read_only("expired")
    assert not subscription_is_read_only("active")
    assert not subscription_is_read_only("grace")
    assert not subscription_is_read_only("cancelled")


def test_clients_may_book() -> None:
    assert clients_may_book("intro_active")
    assert clients_may_book("active")
    assert not clients_may_book("pending_payment")
    assert not clients_may_book("restricted")