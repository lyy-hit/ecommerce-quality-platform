"""第一批 API 自动化测试：用代码重复验证接口行为。"""

from fastapi.testclient import TestClient
import pytest

from inventory import INITIAL_STOCK, stock
from main import app, orders
from payment import paid_orders


client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_test_state():
    """每个测试都从相同库存开始，避免测试之间相互影响。"""
    orders.clear()
    stock.clear()
    stock.update(INITIAL_STOCK)
    paid_orders.clear()


def test_health_check_returns_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_order_returns_pending_order():
    response = client.post(
        "/orders",
        json={"user_id": "user-test", "product_id": "book-001", "quantity": 2},
    )

    assert response.status_code == 201
    order = response.json()
    assert order["user_id"] == "user-test"
    assert order["product_id"] == "book-001"
    assert order["quantity"] == 2
    assert order["status"] == "PENDING_PAYMENT"
    assert order["order_id"].startswith("ORD-")


def test_created_order_can_be_queried():
    create_response = client.post(
        "/orders",
        json={"user_id": "user-query", "product_id": "book-001", "quantity": 1},
    )
    order_id = create_response.json()["order_id"]

    response = client.get(f"/orders/{order_id}")

    assert response.status_code == 200
    assert response.json()["order_id"] == order_id
    assert response.json()["status"] == "PENDING_PAYMENT"


def test_order_quantity_must_be_positive():
    response = client.post(
        "/orders",
        json={"user_id": "user-test", "product_id": "book-test", "quantity": 0},
    )

    assert response.status_code == 422


def test_creating_order_decreases_inventory():
    response = client.post(
        "/orders",
        json={"user_id": "user-stock", "product_id": "book-001", "quantity": 3},
    )

    assert response.status_code == 201
    inventory_response = client.get("/inventory/book-001")
    assert inventory_response.status_code == 200
    assert inventory_response.json()["available"] == 7


def test_insufficient_inventory_rejects_order_without_negative_stock():
    response = client.post(
        "/orders",
        json={"user_id": "user-stock", "product_id": "book-001", "quantity": 11},
    )

    assert response.status_code == 409
    assert response.json()["detail"]["message"] == "库存不足"
    assert client.get("/inventory/book-001").json()["available"] == 10


def test_payment_changes_order_status_to_paid():
    created = client.post(
        "/orders",
        json={"user_id": "user-pay", "product_id": "book-001", "quantity": 1},
    ).json()

    response = client.post(f"/orders/{created['order_id']}/pay")

    assert response.status_code == 200
    assert response.json()["status"] == "PAID"
    assert client.get(f"/orders/{created['order_id']}").json()["status"] == "PAID"


def test_repeated_payment_is_rejected():
    created = client.post(
        "/orders",
        json={"user_id": "user-pay", "product_id": "book-001", "quantity": 1},
    ).json()
    payment_url = f"/orders/{created['order_id']}/pay"
    assert client.post(payment_url).status_code == 200

    response = client.post(payment_url)

    assert response.status_code == 409
    assert client.get(f"/orders/{created['order_id']}").json()["status"] == "PAID"


def test_paying_missing_order_returns_404():
    response = client.post("/orders/ORD-MISSING/pay")

    assert response.status_code == 404


def test_reconciliation_is_clean_for_unpaid_order():
    client.post(
        "/orders",
        json={"user_id": "user-check", "product_id": "book-001", "quantity": 1},
    )

    response = client.get("/reconciliation")

    assert response.status_code == 200
    assert response.json() == {"consistent": True, "difference_count": 0, "differences": []}


def test_reconciliation_detects_order_payment_mismatch():
    created = client.post(
        "/orders",
        json={"user_id": "user-check", "product_id": "book-001", "quantity": 1},
    ).json()
    # 模拟支付记录已经写入，但订单状态更新失败的跨模块异常。
    paid_orders.add(created["order_id"])

    response = client.get("/reconciliation")

    assert response.status_code == 200
    result = response.json()
    assert result["consistent"] is False
    assert result["difference_count"] == 1
    assert result["differences"][0]["order_id"] == created["order_id"]


def test_querying_missing_order_returns_404():
    response = client.get("/orders/ORD-DOES-NOT-EXIST")

    assert response.status_code == 404
    assert response.json() == {"detail": "订单不存在"}
