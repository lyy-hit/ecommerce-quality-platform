# 电商订单全链路质量平台（学习版）

这是一个循序渐进的测试开发练习项目。当前是第 1 阶段：启动一个最小订单 API。后续会逐步增加库存、支付、自动化测试、故障注入、可观测性，以及 AI 测试 Agent 和评测集。

## 需要准备

- Python 3.10 或更新版本
- 终端（Windows 可以使用 PowerShell）

## 第一次运行

在项目目录打开 PowerShell，依次执行：

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

如果 PowerShell 阻止虚拟环境激活，可以在当前终端运行下面的命令，然后重新激活：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

启动成功后访问：

- `http://127.0.0.1:8000/health`：健康检查
- `http://127.0.0.1:8000/inventory/book-001`：查询演示商品库存（初始为 10）
- `POST /orders/{order_id}/pay`：支付订单并更新状态
- `GET /reconciliation`：对账订单状态与支付记录
- `http://127.0.0.1:8000/docs`：交互式 API 文档，可以直接试接口

## 创建和查询订单

在 `/docs` 页面展开 `POST /orders`，点击 **Try it out**，使用：

```json
{
  "user_id": "user-001",
  "product_id": "book-001",
  "quantity": 2
}
```

成功时会得到类似下面的响应。演示商品 `book-001` 初始库存为 10，创建成功后会先扣减相应库存：

```json
{
  "order_id": "ORD-0001",
  "user_id": "user-001",
  "product_id": "book-001",
  "quantity": 2,
  "status": "PENDING_PAYMENT"
}
```

复制响应中的 `order_id`，在 `GET /orders/{order_id}` 中查询订单。查询 `GET /inventory/book-001` 可以看到剩余库存。库存不足时创建订单会返回 HTTP 409，且不会创建订单或扣成负库存；数量填 0 或负数时返回参数校验错误；查询不存在的订单会返回 404。

订单创建后状态是 `PENDING_PAYMENT`。在 `/docs` 调用 `POST /orders/{order_id}/pay` 后会变为 `PAID`；对同一订单重复调用会返回 HTTP 409，避免重复扣款。

调用 `GET /reconciliation` 可以对账订单状态和支付记录。正常时返回 `consistent: true`；发现差异时会返回订单编号、两边的状态和原因。第二个自动化测试会模拟“支付记录已写入但订单状态未更新”，确认对账能够检出该问题。

## 关键概念

- **API**：程序之间调用的接口。这里用 HTTP 请求创建和查询订单。
- **FastAPI**：Python Web 框架，负责接收请求、校验输入和返回 JSON。
- **Uvicorn**：运行 FastAPI 程序的本地服务器。
- **内存存储**：当前订单只保存在程序运行时的内存中，停止或重启服务会清空。这是教学阶段的简化，之后会改用数据库。
- **库存模块**：`inventory.py` 负责查询和预占库存；目前与订单 API 在同一个 Python 进程中运行，不是独立部署的微服务。
- **支付模块**：`payment.py` 模拟支付成功和防重复支付，订单与支付状态目前都保存在内存中。
- **对账**：逐笔比较订单状态和支付记录，帮助发现跨模块更新失败造成的不一致；当前对账范围是本地内存中的数据。
- **HTTP 409**：库存不足时表示请求与当前库存状态冲突，接口拒绝创建订单。
- **`/docs`**：FastAPI 根据接口定义自动生成的试用页面，不需要额外安装 API 调试工具。

## 当前目录

```text
.
├── main.py          # API 和暂存订单数据
├── inventory.py     # 库存查询与预占逻辑
├── payment.py       # 支付模拟与防重复支付
├── test_main.py     # API 自动化测试
├── requirements.txt # Python 依赖清单
├── README.md        # 安装、运行和概念说明
└── .gitignore       # 告诉 Git 忽略虚拟环境和缓存
```

## 停止服务

回到运行服务的终端按 `Ctrl+C`。

## 运行自动化测试

先在项目目录打开另一个 PowerShell 窗口，并激活虚拟环境（如果执行策略拦截激活脚本，可先运行 `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`）：

```powershell
.venv\Scripts\Activate.ps1
python -m pytest -v
```

测试会通过 FastAPI 测试客户端直接调用应用，不需要先打开浏览器，也不会占用 8000 端口。`12 passed` 表示当前十二个检查点全部通过；失败时 pytest 会显示具体测试和断言位置。
