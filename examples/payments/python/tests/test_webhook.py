"""Oracles for spec PAY-012. Human-approved and hash-locked: do not edit without re-approval."""
from hypothesis import given, strategies as st

from payments.webhook import Order, WebhookEvent, apply_webhook

events = st.lists(
    st.builds(
        WebhookEvent,
        idempotency_key=st.sampled_from(["k1", "k2", "k3", "k4"]),
        amount=st.integers(min_value=-50, max_value=500),
    ),
    max_size=30,
)
totals = st.integers(min_value=1, max_value=1000)


# REQ: PAY-012.1
@given(total=totals, stream=events)
def test_a_key_changes_the_order_at_most_once(total, stream):
    order = Order(total=total)
    applied = set()
    for event in stream:
        before = order.charged
        result = apply_webhook(order, event)
        if event.idempotency_key in applied:
            assert result == "duplicate"
            assert order.charged == before
        if result == "applied":
            applied.add(event.idempotency_key)


# REQ: PAY-012.2
@given(total=totals, stream=events)
def test_never_charged_above_total_and_rejects_leave_order_unchanged(total, stream):
    order = Order(total=total)
    for event in stream:
        before = (order.charged, order.status, set(order.seen_keys))
        result = apply_webhook(order, event)
        assert 0 <= order.charged <= order.total
        if result == "rejected":
            assert (order.charged, order.status, order.seen_keys) == before


# REQ: PAY-012.2
def test_amount_larger_than_total_is_rejected():
    order = Order(total=100)
    assert apply_webhook(order, WebhookEvent("k1", 101)) == "rejected"
    assert order.charged == 0


# REQ: PAY-012.3
def test_status_is_paid_exactly_when_fully_charged():
    order = Order(total=100)
    assert apply_webhook(order, WebhookEvent("k1", 60)) == "applied"
    assert order.status == "pending"
    assert apply_webhook(order, WebhookEvent("k2", 40)) == "applied"
    assert order.status == "paid"
