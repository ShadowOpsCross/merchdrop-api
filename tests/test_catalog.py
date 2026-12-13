from httpx import AsyncClient


async def test_catalog_full_flow(client: AsyncClient) -> None:
    drop_payload = {
        "title": "Test Cyber Drop",
        "slug": "test-cyber-drop",
        "description": "Тестовий реліз",
        "starts_at": "2026-12-15T12:00:00Z",
        "is_active": True,
    }
    resp = await client.post("/api/v1/catalog/drops", json=drop_payload)
    assert resp.status_code == 201
    drop_data = resp.json()
    drop_id = drop_data["id"]
    assert drop_data["slug"] == "test-cyber-drop"

    dup_resp = await client.post("/api/v1/catalog/drops", json=drop_payload)
    assert dup_resp.status_code == 409

    product_payload = {
        "drop_id": drop_id,
        "name": "Test Tactical Tee",
        "slug": "test-tactical-tee",
        "base_price": "1299.50",
        "variants": [
            {"sku": "TEST-TEE-S", "size": "S", "stock_quantity": 3},
            {"sku": "TEST-TEE-L", "size": "L", "stock_quantity": 7},
        ],
    }
    prod_resp = await client.post("/api/v1/catalog/products", json=product_payload)
    assert prod_resp.status_code == 201
    assert len(prod_resp.json()["variants"]) == 2

    detail_resp = await client.get("/api/v1/catalog/drops/test-cyber-drop")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert len(detail["products"]) == 1
    assert detail["products"][0]["variants"][0]["sku"] == "TEST-TEE-S"


async def test_get_nonexistent_drop_returns_404(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/catalog/drops/unknown-slug-999")
    assert resp.status_code == 404
