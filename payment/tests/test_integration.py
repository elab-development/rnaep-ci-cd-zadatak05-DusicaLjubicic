# Integracioni testovi za payment servis

import pytest
import os
from unittest.mock import patch, MagicMock
import redis as redis_lib


REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", None)


@pytest.fixture(scope="module")
def real_redis():
    client = redis_lib.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        password=REDIS_PASSWORD,
        decode_responses=True
    )
    yield client
    client.flushdb()


class TestRedisConnection:
    def test_redis_is_reachable(self, real_redis):
        assert real_redis.ping() is True

    def test_set_and_get_value(self, real_redis):
        real_redis.set("test_key", "test_value")
        value = real_redis.get("test_key")
        assert value == "test_value"

    def test_delete_key(self, real_redis):
        real_redis.set("to_delete", "1")
        real_redis.delete("to_delete")
        assert real_redis.get("to_delete") is None


class TestRedisStream:
    def test_xadd_creates_stream_entry(self, real_redis):
        stream_key = "test_order_completed"
        message_id = real_redis.xadd(
            stream_key,
            {"pk": "order-1", "status": "completed", "total": "120.0"}
        )
        assert message_id is not None

    def test_xread_returns_added_message(self, real_redis):
        stream_key = "test_order_read"
        real_redis.xadd(stream_key, {"product_id": "prod-1", "quantity": "2"})
        messages = real_redis.xread({stream_key: "0"}, count=1)
        assert len(messages) > 0
        assert messages[0][0] == stream_key

    def test_xgroup_create_and_read(self, real_redis):
        stream_key = "test_refund_order"
        group_name = "test-payment-group"

        real_redis.xadd(stream_key, {"pk": "order-refund-1"})
        try:
            real_redis.xgroup_create(stream_key, group_name, id="0")
        except Exception:
            pass  

        results = real_redis.xreadgroup(
            group_name, "consumer-1",
            {stream_key: ">"},
            count=1
        )
        assert results is not None


class TestOrderHashStorage:

    def test_store_and_retrieve_order_data(self, real_redis):
        order_key = "order:integration-test-001"
        order_data = {
            "product_id": "prod-abc",
            "price": "100.0",
            "fee": "20.0",
            "total": "120.0",
            "quantity": "1",
            "status": "pending"
        }
        real_redis.hset(order_key, mapping=order_data)
        retrieved = real_redis.hgetall(order_key)
        assert retrieved["product_id"] == "prod-abc"
        assert retrieved["status"] == "pending"
        assert retrieved["total"] == "120.0"

    def test_update_order_status(self, real_redis):
        order_key = "order:integration-test-002"
        real_redis.hset(order_key, mapping={"status": "pending", "pk": "002"})
        real_redis.hset(order_key, "status", "completed")
        status = real_redis.hget(order_key, "status")
        assert status == "completed"
