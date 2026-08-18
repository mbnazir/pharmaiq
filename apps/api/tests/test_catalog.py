from app.core.database import SessionLocal
from app.repositories.catalog import CatalogRepository
from tests.test_auth import login, seed


def test_create_and_get_medicine(client):
    tenant_id, _ = seed("admin1@example.com", "alpha")
    tokens = login(client, "alpha", "admin1@example.com")
    headers = {
        "Authorization": f"Bearer {tokens['access_token']}",
        "X-Tenant-ID": tenant_id,
    }

    response = client.post(
        "/api/v1/catalog/medicines",
        json={
            "brand_name": "Panadol Extra",
            "pack_size": "20s",
            "barcode": "1234567890123",
            "unit_price": "50.00",
            "mrp": "55.00",
        },
        headers=headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["brand_name"] == "Panadol Extra"
    assert data["barcode"] == "1234567890123"
    medicine_id = data["id"]

    get_response = client.get(
        f"/api/v1/catalog/medicines/{medicine_id}",
        headers=headers,
    )
    assert get_response.status_code == 200
    assert get_response.json()["id"] == medicine_id


def test_list_medicines_pagination_and_search(client):
    tenant_id, _ = seed("admin2@example.com", "beta")
    tokens = login(client, "beta", "admin2@example.com")
    headers = {
        "Authorization": f"Bearer {tokens['access_token']}",
        "X-Tenant-ID": tenant_id,
    }

    client.post(
        "/api/v1/catalog/medicines",
        json={
            "brand_name": "Brufen 400mg",
            "pack_size": "10s",
            "barcode": "9876543210987",
            "unit_price": "30.00",
            "mrp": "35.00",
        },
        headers=headers,
    )
    client.post(
        "/api/v1/catalog/medicines",
        json={
            "brand_name": "Disprin 300mg",
            "pack_size": "10s",
            "barcode": "5555555555555",
            "unit_price": "10.00",
            "mrp": "12.00",
        },
        headers=headers,
    )

    search_response = client.get(
        "/api/v1/catalog/medicines?q=Brufen",
        headers=headers,
    )
    assert search_response.status_code == 200
    res_data = search_response.json()
    items = res_data["items"]
    assert len(items) >= 1
    assert any(item["brand_name"] == "Brufen 400mg" for item in items)

    # Test signed cursor pagination
    paged_response = client.get(
        "/api/v1/catalog/medicines?limit=1",
        headers=headers,
    )
    assert paged_response.status_code == 200
    paged_data = paged_response.json()
    assert len(paged_data["items"]) == 1
    assert paged_data["next_cursor"] is not None


def test_cross_tenant_catalog_isolation(client):
    tenant_a_id, _ = seed("user_a@example.com", "tenant-a")
    tenant_b_id, _ = seed("user_b@example.com", "tenant-b")

    tokens_a = login(client, "tenant-a", "user_a@example.com")
    tokens_b = login(client, "tenant-b", "user_b@example.com")

    headers_a = {
        "Authorization": f"Bearer {tokens_a['access_token']}",
        "X-Tenant-ID": tenant_a_id,
    }
    headers_b = {
        "Authorization": f"Bearer {tokens_b['access_token']}",
        "X-Tenant-ID": tenant_b_id,
    }

    # Create medicine in Tenant A
    post_res = client.post(
        "/api/v1/catalog/medicines",
        json={
            "brand_name": "Augmentin 625mg",
            "pack_size": "6s",
            "barcode": "111222333444",
            "unit_price": "150.00",
            "mrp": "170.00",
        },
        headers=headers_a,
    )
    assert post_res.status_code == 201
    med_a_id = post_res.json()["id"]

    # Try fetching medicine from Tenant B
    get_res = client.get(
        f"/api/v1/catalog/medicines/{med_a_id}",
        headers=headers_b,
    )
    assert get_res.status_code == 404

    # Direct repository check for tenant scoping
    with SessionLocal() as session:
        repo_b = CatalogRepository(session, tenant_b_id)
        assert repo_b.get_medicine(med_a_id) is None
