"""库存模块：本阶段在同一进程内模拟库存服务。"""

from fastapi import HTTPException

# 教学用初始库存。服务重启后会恢复到这里的数量。
INITIAL_STOCK = {"book-001": 10}
stock: dict[str, int] = INITIAL_STOCK.copy()


def reserve(product_id: str, quantity: int) -> int:
    """预占库存并返回剩余量；库存不足时不修改库存。"""
    available = stock.get(product_id, 0)
    if available < quantity:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "库存不足",
                "product_id": product_id,
                "available": available,
                "requested": quantity,
            },
        )

    stock[product_id] = available - quantity
    return stock[product_id]


def get_stock(product_id: str) -> int:
    """查询商品当前可用库存，未配置的商品视为 0。"""
    return stock.get(product_id, 0)
