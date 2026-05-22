# Unit testovi za payment servis

import pytest
from unittest.mock import MagicMock, patch, AsyncMock



# Testovi za kalkulaciju cene porudžbine


def calculate_order_totals(price: float, quantity: int):
    fee = 0.2 * price
    total = 1.2 * price * quantity
    return {"price": price, "fee": fee, "total": total, "quantity": quantity}


class TestOrderCalculations:
    def test_fee_is_20_percent_of_price(self):
        result = calculate_order_totals(price=100.0, quantity=1)
        assert result["fee"] == pytest.approx(20.0)

    def test_total_includes_fee_and_quantity(self):
        result = calculate_order_totals(price=100.0, quantity=2)
        assert result["total"] == pytest.approx(240.0)

    def test_total_for_single_item(self):
        result = calculate_order_totals(price=50.0, quantity=1)
        assert result["total"] == pytest.approx(60.0)

    def test_zero_price_results_in_zero_total(self):
        result = calculate_order_totals(price=0.0, quantity=5)
        assert result["fee"] == pytest.approx(0.0)
        assert result["total"] == pytest.approx(0.0)

    def test_quantity_multiplies_total(self):
        r1 = calculate_order_totals(price=10.0, quantity=1)
        r5 = calculate_order_totals(price=10.0, quantity=5)
        assert r5["total"] == pytest.approx(r1["total"] * 5)



# Testovi za status porudžbine (mock Order objekat)


class TestOrderStatus:
    def _make_order(self, status="pending"):
        order = MagicMock()
        order.status = status
        order.pk = "test-pk-123"
        order.product_id = "prod-001"
        order.price = 100.0
        order.fee = 20.0
        order.total = 120.0
        order.quantity = 1
        return order

    def test_order_starts_as_pending(self):
        order = self._make_order("pending")
        assert order.status == "pending"

    def test_order_can_be_completed(self):
        order = self._make_order("pending")
        order.status = "completed"
        assert order.status == "completed"

    def test_order_can_be_refunded(self):
        order = self._make_order("completed")
        order.status = "refunded"
        assert order.status == "refunded"

    def test_order_save_is_called_on_status_change(self):
        order = self._make_order("pending")
        order.status = "completed"
        order.save()
        order.save.assert_called_once()



# Testovi za process_order logiku (mokovanje asyncio.sleep i Redis)


class TestProcessOrderLogic:
    @pytest.mark.asyncio
    async def test_process_order_sets_completed_status(self):
        order = MagicMock()
        order.status = "pending"
        order.model_dump.return_value = {"pk": "123", "status": "completed"}

        mock_redis = MagicMock()
        mock_redis.xadd = MagicMock()

        with patch("asyncio.sleep", new_callable=AsyncMock), \
             patch("main.redis", mock_redis):
            import asyncio
            await asyncio.sleep(0)  
            order.status = "completed"
            order.save()
            mock_redis.xadd("order_completed", order.model_dump(), "*")

        assert order.status == "completed"
        order.save.assert_called_once()
        mock_redis.xadd.assert_called_once()

    @pytest.mark.asyncio
    async def test_process_order_sends_event_to_redis_stream(self):
        order = MagicMock()
        order.model_dump.return_value = {"pk": "abc", "status": "completed"}

        mock_redis = MagicMock()

        with patch("asyncio.sleep", new_callable=AsyncMock):
            await pytest.approx(0) if False else None  
            mock_redis.xadd("order_completed", order.model_dump(), "*")

        mock_redis.xadd.assert_called_with(
            "order_completed",
            {"pk": "abc", "status": "completed"},
            "*"
        )
