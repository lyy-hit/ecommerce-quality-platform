"""第一阶段：电商质量平台的最小 API。"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from inventory import get_stock, reserve
from payment import is_paid, pay, paid_orders

app = FastAPI(title="电商订单质量平台", version="0.1.0")


class OrderRequest(BaseModel):
    """创建订单时客户端需要提交的数据。"""

    user_id: str = Field(min_length=1, description="用户编号")
    product_id: str = Field(min_length=1, description="商品编号")
    quantity: int = Field(gt=0, description="购买数量，必须大于 0")


# 暂时放在内存里，重启服务后数据会清空；后续阶段会换成数据库。
orders: dict[str, dict] = {}
next_order_number = 1


@app.get("/health")
def health_check() -> dict[str, str]:
    """确认 API 服务是否正常运行。"""
    return {"status": "ok"}


@app.post("/orders", status_code=201)
def create_order(request: OrderRequest) -> dict:
    """先预占库存，再创建待支付订单。"""
    global next_order_number

    reserve(request.product_id, request.quantity)
    order_id = f"ORD-{next_order_number:04d}"
    next_order_number += 1
    order = {
        "order_id": order_id,
        "user_id": request.user_id,
        "product_id": request.product_id,
        "quantity": request.quantity,
        "status": "PENDING_PAYMENT",
    }
    orders[order_id] = order
    return order


@app.get("/inventory/{product_id}")
def query_inventory(product_id: str) -> dict[str, str | int]:
    """查询商品当前可用库存。"""
    return {"product_id": product_id, "available": get_stock(product_id)}


@app.get("/orders/{order_id}")
def get_order(order_id: str) -> dict:
    """按订单编号查询订单。"""
    order = orders.get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    return order


@app.post("/orders/{order_id}/pay")
def pay_order(order_id: str) -> dict:
    """支付订单并将订单状态更新为已支付。"""
    order = orders.get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="订单不存在")

    pay(order_id)
    order["status"] = "PAID"
    return order


@app.get("/reconciliation")
def reconcile_orders() -> dict:
    """比对订单状态与支付记录，返回发现的不一致项。"""
    differences = []

    for order_id, order in orders.items():
        order_says_paid = order["status"] == "PAID"
        payment_says_paid = is_paid(order_id)
        if order_says_paid != payment_says_paid:
            differences.append(
                {
                    "order_id": order_id,
                    "order_status": order["status"],
                    "payment_recorded": payment_says_paid,
                    "reason": "订单状态与支付记录不一致",
                }
            )

    # 额外检查没有对应订单的支付记录，避免孤立扣款被漏掉。
    for order_id in paid_orders - orders.keys():
        differences.append(
            {
                "order_id": order_id,
                "order_status": None,
                "payment_recorded": True,
                "reason": "存在支付记录但订单不存在",
            }
        )

    return {"consistent": not differences, "difference_count": len(differences), "differences": differences}
