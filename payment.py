"""支付模块：用内存状态模拟支付，后续可替换为真实支付服务。"""

from fastapi import HTTPException

paid_orders: set[str] = set()


def is_paid(order_id: str) -> bool:
    """返回支付模块是否记录了该订单的成功支付。"""
    return order_id in paid_orders


def pay(order_id: str) -> None:
    """模拟对订单扣款；同一订单最多成功支付一次。"""
    if order_id in paid_orders:
        raise HTTPException(status_code=409, detail="订单已支付，不能重复扣款")
    paid_orders.add(order_id)
