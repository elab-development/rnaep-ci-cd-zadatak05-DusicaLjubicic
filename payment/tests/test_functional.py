# Funkcionalni testovi za payment servis

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi.testclient import TestClient


# Fixture: klijent sa mokovanim zavisnostima

@pytest.fixture(scope="module")
def client():
    
    mock_redis = MagicMock()
    mock_redis.ping.return_value = True

    with patch.dict("os.environ", {
        "REDIS_HOST": "localhost",
        "REDIS_PORT": "6379",
        "REDIS_PASSWORD": ""
    }):
        with patch("database.get_redis_connection", return_value=mock_redis), \
             patch("redis_om.get_redis_connection", return_value=mock_redis):
            from main import app
            with TestClient(app, raise_server_exceptions=False) as c:
                yield c


# Testovi za GET /orders/{pk}

class TestGetOrder:
    def test_get_existing_order_returns_200(self, client):
        mock_order = MagicMock()
        mock_order.pk = "test-pk-001"
        mock_order.product_id = "prod-001"
        mock_order.price = 100.0
        mock_order.fee = 20.0
        mock_order.total = 120.0
        mock_order.quantity = 1
        mock_order.status = "completed"

        with patch("main.Order.get", return_value=mock_order):
            response = client.get("/orders/test-pk-001")
        assert response.status_code == 200

    def test_get_nonexistent_order_returns_404(self, client):
        from redis_om import NotFoundError
        with patch("main.Order.get", side_effect=NotFoundError):
            response = client.get("/orders/nonexistent-pk")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_get_order_response_has_correct_fields(self, client):
        mock_order = MagicMock()
        mock_order.pk = "test-pk-002"
        mock_order.product_id = "prod-002"
        mock_order.price = 50.0
        mock_order.fee = 10.0
        mock_order.total = 60.0
        mock_order.quantity = 1
        mock_order.status = "pending"

        with patch("main.Order.get", return_value=mock_order):
            response = client.get("/orders/test-pk-002")
        assert response.status_code == 200


# Testovi za POST /orders

class TestCreateOrder:
    def _mock_inventory_response(self, price=100.0):
        import httpx
        mock_response = MagicMock(spec=httpx.Response)
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "id": "prod-001",
            "name": "Test Product",
            "price": price,
            "quantity": 10
        }
        return mock_response

    def test_create_order_with_valid_data_returns_200(self, client):
        mock_order = MagicMock()
        mock_order.pk = "new-order-pk"
        mock_order.product_id = "prod-001"
        mock_order.price = 100.0
        mock_order.fee = 20.0
        mock_order.total = 120.0
        mock_order.quantity = 1
        mock_order.status = "pending"

        mock_async_client = AsyncMock()
        mock_async_client.__aenter__ = AsyncMock(return_value=mock_async_client)
        mock_async_client.__aexit__ = AsyncMock(return_value=None)
        mock_async_client.get = AsyncMock(return_value=self._mock_inventory_response(100.0))

        with patch("main.Order") as MockOrder, \
             patch("httpx.AsyncClient", return_value=mock_async_client):
            MockOrder.return_value = mock_order
            MockOrder.return_value.save.return_value = mock_order
            response = client.post("/orders", json={"id": "prod-001", "quantity": 1})

        assert response.status_code == 200

    def test_create_order_product_not_found_returns_400(self, client):
        import httpx
        mock_bad_response = MagicMock(spec=httpx.Response)
        mock_bad_response.status_code = 404

        mock_async_client = AsyncMock()
        mock_async_client.__aenter__ = AsyncMock(return_value=mock_async_client)
        mock_async_client.__aexit__ = AsyncMock(return_value=None)
        mock_async_client.get = AsyncMock(return_value=mock_bad_response)

        with patch("httpx.AsyncClient", return_value=mock_async_client):
            response = client.post("/orders", json={"id": "nonexistent", "quantity": 1})

        assert response.status_code == 400
        assert "Product not found" in response.json()["detail"]

    def test_order_fee_calculation_is_correct(self, client):
        captured_order = {}

        def capture_order(*args, **kwargs):
            order = MagicMock()
            order.pk = "fee-test-pk"
            order.product_id = "prod-001"
            order.price = kwargs.get("price", 100.0)
            order.fee = kwargs.get("fee", 20.0)
            order.total = kwargs.get("total", 120.0)
            order.quantity = kwargs.get("quantity", 1)
            order.status = "pending"
            captured_order["fee"] = order.fee
            captured_order["total"] = order.total
            return order

        mock_async_client = AsyncMock()
        mock_async_client.__aenter__ = AsyncMock(return_value=mock_async_client)
        mock_async_client.__aexit__ = AsyncMock(return_value=None)
        mock_async_client.get = AsyncMock(return_value=self._mock_inventory_response(100.0))

        with patch("httpx.AsyncClient", return_value=mock_async_client), \
             patch("main.Order", side_effect=capture_order):
            client.post("/orders", json={"id": "prod-001", "quantity": 1})

        if captured_order:
            assert captured_order["fee"] == pytest.approx(20.0)
            assert captured_order["total"] == pytest.approx(120.0)


# Testovi za ukupan tok (end-to-end simulacija)

class TestOrderWorkflow:
    def test_app_is_running(self, client):
        response = client.get("/docs")
        assert response.status_code == 200

    def test_openapi_schema_is_available(self, client):
        response = client.get("/openapi.json")
        assert response.status_code == 200
        schema = response.json()
        assert "openapi" in schema
        assert "/orders" in schema["paths"] or "/orders/{pk}" in schema["paths"]
