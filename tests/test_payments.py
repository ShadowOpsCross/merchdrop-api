import hashlib
import hmac
import json

from httpx import AsyncClient

from merchdrop_api.core.config import settings


def _sign_payload(raw_bytes: bytes) -> str:
    return hmac.new(
        key=settings.PAYMENT_WEBHOOK_SECRET.encode("utf-8"),
        msg=raw_bytes,
        digestmod=hashlib.sha256,
    ).hexdigest()


async def _setup_order(
    client: AsyncClient, slug_suffix: str, initial_stock: int = 5
) -> tuple[int, int, str]:
    """Допоміжна функція: створює дроп, товар і замовлення на 2 одиниці."""
    drop_slug = f"pay-drop-{slug_suffix}"
    drop_resp = await client.post(
        "/api/v1/catalog/drops",
        json={
            "title": f"Payment Drop {slug_suffix}",
            "slug": drop_slug,
            "starts_at": "2026-12-15T12:00:00Z",
            "is_active": True,
        },
    )
    assert drop_resp.status_code == 201
    drop_id = drop_resp.json()["id"]

    prod_resp = await client.post(
        "/api/v1/catalog/products",
        json={
            "drop_id": drop_id,
            "name": f"Merch Tee {slug_suffix}",
            "slug": f"merch-tee-{slug_suffix}",
            "base_price": "1500.00",
            "variants": [
                {
                    "sku": f"PAY-TEE-{slug_suffix.upper()}",
                    "size": "L",
                    "stock_quantity": initial_stock,
                }
            ],
        },
    )
    assert prod_resp.status_code == 201
    variant_id = prod_resp.json()["variants"][0]["id"]

    order_resp = await client.post(
        "/api/v1/orders",
        json={
            "customer_email": "buyer@example.com",
            "customer_name": "Arsenii",
            "shipping_address": "Sumy, Nova Poshta #1",
            "items": [{"variant_id": variant_id, "quantity": 2}],
        },
    )
    assert order_resp.status_code == 201
    order_id = order_resp.json()["id"]
    return order_id, variant_id, drop_slug


async def test_payment_checkout_and_idempotent_webhook(client: AsyncClient) -> None:
    order_id, _, _ = await _setup_order(client, "success", initial_stock=5)

    chk_1 = await client.post(f"/api/v1/payments/checkout/{order_id}")
    assert chk_1.status_code == 200
    intent_id = chk_1.json()["payment_intent_id"]
    assert intent_id.startswith("pi_merch_")

    chk_2 = await client.post(f"/api/v1/payments/checkout/{order_id}")
    assert chk_2.status_code == 200
    assert chk_2.json()["payment_intent_id"] == intent_id

    webhook_body = json.dumps(
        {
            "event_id": "evt_test_001",
            "event_type": "payment_intent.succeeded",
            "payment_intent_id": intent_id,
        }
    ).encode("utf-8")

    bad_sig_resp = await client.post(
        "/api/v1/payments/webhook",
        content=webhook_body,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Signature": "forged_signature_123",
        },
    )
    assert bad_sig_resp.status_code == 401

    valid_sig = _sign_payload(webhook_body)
    ok_resp = await client.post(
        "/api/v1/payments/webhook",
        content=webhook_body,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Signature": valid_sig,
        },
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["status"] == "paid"

    dup_resp = await client.post(
        "/api/v1/payments/webhook",
        content=webhook_body,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Signature": valid_sig,
        },
    )
    assert dup_resp.status_code == 200
    assert dup_resp.json()["status"] == "paid"

    cancel_paid = await client.post(f"/api/v1/orders/{order_id}/cancel")
    assert cancel_paid.status_code == 409


async def test_payment_failed_and_manual_cancel_restock_inventory(client: AsyncClient) -> None:
    order_id, _, drop_slug = await _setup_order(client, "failed", initial_stock=5)

    chk = await client.post(f"/api/v1/payments/checkout/{order_id}")
    intent_id = chk.json()["payment_intent_id"]

    fail_body = json.dumps(
        {
            "event_id": "evt_test_fail_001",
            "event_type": "payment_intent.payment_failed",
            "payment_intent_id": intent_id,
        }
    ).encode("utf-8")

    fail_resp = await client.post(
        "/api/v1/payments/webhook",
        content=fail_body,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Signature": _sign_payload(fail_body),
        },
    )
    assert fail_resp.status_code == 200
    assert fail_resp.json()["status"] == "cancelled"

    drop_detail = await client.get(f"/api/v1/catalog/drops/{drop_slug}")
    restored_stock = drop_detail.json()["products"][0]["variants"][0]["stock_quantity"]
    assert restored_stock == 5

    order_id_2, _, drop_slug_2 = await _setup_order(client, "cancel", initial_stock=4)
    cancel_resp = await client.post(f"/api/v1/orders/{order_id_2}/cancel")
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"

    drop_detail_2 = await client.get(f"/api/v1/catalog/drops/{drop_slug_2}")
    restored_stock_2 = drop_detail_2.json()["products"][0]["variants"][0]["stock_quantity"]
    assert restored_stock_2 == 4
