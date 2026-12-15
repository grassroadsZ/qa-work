from __future__ import annotations
"""本地模拟券商服务：7 个接口 + SQLite fund_account/orders，供 M1-M5 自测验收。
启动: uvicorn app:app --port 9001（在 dev-mock 目录，用 backend/.venv）"""
import sqlite3
import time
import uuid
from decimal import Decimal
from pathlib import Path

from fastapi import Cookie, FastAPI, Header, HTTPException, Response
from pydantic import BaseModel

DB = Path(__file__).parent / "mock.db"
app = FastAPI(title="dev-mock broker")


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init():
    c = conn()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS fund_account(
      cust_id TEXT PRIMARY KEY, status TEXT, available_balance TEXT, frozen_amount TEXT);
    CREATE TABLE IF NOT EXISTS orders(
      entrust_no TEXT PRIMARY KEY, cust_id TEXT, stock_code TEXT, entrust_bs TEXT,
      entrust_amount INTEGER, entrust_price TEXT, status TEXT);
    """)
    c.execute("INSERT OR IGNORE INTO fund_account VALUES('100001','正常','1000000.00','0.00')")
    c.execute("INSERT OR IGNORE INTO fund_account VALUES('100002','正常','500000.00','0.00')")
    c.commit()
    c.close()


init()
LOGIN_COUNTS = {"user": 0, "admin": 0}


class LoginIn(BaseModel):
    cust_id: str
    password: str


class CustIn(BaseModel):
    cust_id: str


class OpenIn(BaseModel):
    cust_id: str
    init_amount: str = "500000"


class FundIn(BaseModel):
    cust_id: str
    amount: str = "1000"


class OrderIn(BaseModel):
    cust_id: str
    stock_code: str
    entrust_bs: str
    entrust_amount: int
    entrust_price: str
    ext_info: dict | None = None


class QueryIn(BaseModel):
    cust_id: str
    entrust_no: str


def ok(data):
    return {"code": 0, "message": "ok", "data": data}


@app.post("/api/login")
def login(body: LoginIn):
    LOGIN_COUNTS["user"] += 1
    if body.password != "123456":
        return {"code": 1001, "message": "密码错误", "data": None}
    return ok({"token": f"mock-token-{body.cust_id}", "cust_id": body.cust_id})


@app.post("/api/account/open")
def account_open(body: OpenIn, authorization: str = Header(default="")):
    """开户（幂等）：不存在则按 init_amount 建户，已存在返回现有账户并恢复正常状态。"""
    c = conn()
    row = c.execute("SELECT * FROM fund_account WHERE cust_id=?", (body.cust_id,)).fetchone()
    created = row is None
    if created:
        c.execute("INSERT INTO fund_account VALUES(?,?,?,?)",
                  (body.cust_id, "正常", str(Decimal(body.init_amount)), "0.00"))
    elif row["status"] != "正常":
        c.execute("UPDATE fund_account SET status='正常' WHERE cust_id=?", (body.cust_id,))
    c.commit()
    row = c.execute("SELECT * FROM fund_account WHERE cust_id=?", (body.cust_id,)).fetchone()
    c.close()
    return ok({"cust_id": row["cust_id"], "status": row["status"], "created": created,
               "available_balance": float(row["available_balance"]),
               "frozen_amount": float(row["frozen_amount"])})


@app.post("/api/account/fund")
def account_fund(body: FundIn, authorization: str = Header(default="")):
    """入金：可用余额增加 amount。"""
    c = conn()
    row = c.execute("SELECT * FROM fund_account WHERE cust_id=?", (body.cust_id,)).fetchone()
    if not row:
        c.close()
        return {"code": 1002, "message": "客户不存在", "data": None}
    balance = Decimal(row["available_balance"]) + Decimal(body.amount)
    c.execute("UPDATE fund_account SET available_balance=? WHERE cust_id=?",
              (str(balance), body.cust_id))
    c.commit()
    c.close()
    return ok({"cust_id": body.cust_id, "status": row["status"],
               "available_balance": float(balance),
               "frozen_amount": float(row["frozen_amount"])})


@app.post("/api/account/query")
def account_query(body: CustIn, authorization: str = Header(default="")):
    c = conn()
    row = c.execute("SELECT * FROM fund_account WHERE cust_id=?", (body.cust_id,)).fetchone()
    c.close()
    if not row:
        return {"code": 1002, "message": "客户不存在", "data": None}
    return ok({"cust_id": row["cust_id"], "status": row["status"],
               "available_balance": float(row["available_balance"]),
               "frozen_amount": float(row["frozen_amount"])})


@app.post("/api/order/orderAdd")
def order_add(body: OrderIn, authorization: str = Header(default="")):
    delay_ms = int((body.ext_info or {}).get("delay_ms") or 0)
    if delay_ms:  # M5 并发验收：模拟慢接口，观察批次并发与账号租约
        time.sleep(min(delay_ms, 5000) / 1000)
    c = conn()
    row = c.execute("SELECT * FROM fund_account WHERE cust_id=?", (body.cust_id,)).fetchone()
    if not row or row["status"] != "正常":
        c.close()
        return {"code": 1003, "message": "账户状态异常", "data": None}
    amount = Decimal(body.entrust_price) * body.entrust_amount
    if body.entrust_bs == "1" and Decimal(row["available_balance"]) < amount:
        c.close()
        return {"code": 1004, "message": "资金不足", "data": None}
    entrust_no = uuid.uuid4().hex[:12].upper()
    if body.entrust_bs == "1":
        c.execute("UPDATE fund_account SET available_balance=?, frozen_amount=? WHERE cust_id=?",
                  (str(Decimal(row["available_balance"]) - amount),
                   str(Decimal(row["frozen_amount"]) + amount), body.cust_id))
    c.execute("INSERT INTO orders VALUES(?,?,?,?,?,?,?)",
              (entrust_no, body.cust_id, body.stock_code, body.entrust_bs,
               body.entrust_amount, body.entrust_price, "已报"))
    c.commit()
    c.close()
    return ok({"entrust_no": entrust_no, "status": "已报"})


@app.post("/api/order/orderQuery")
def order_query(body: QueryIn, authorization: str = Header(default="")):
    c = conn()
    row = c.execute("SELECT * FROM orders WHERE entrust_no=? AND cust_id=?",
                    (body.entrust_no, body.cust_id)).fetchone()
    c.close()
    if not row:
        return {"code": 1005, "message": "委托不存在", "data": None}
    return ok({"entrust_no": row["entrust_no"], "stock_code": row["stock_code"],
               "status": row["status"]})


@app.post("/api/order/cancel")
def order_cancel(body: QueryIn, authorization: str = Header(default="")):
    c = conn()
    row = c.execute("SELECT * FROM orders WHERE entrust_no=? AND cust_id=?",
                    (body.entrust_no, body.cust_id)).fetchone()
    if not row:
        c.close()
        return {"code": 1005, "message": "委托不存在", "data": None}
    if row["status"] == "已报" and row["entrust_bs"] == "1":
        amount = Decimal(row["entrust_price"]) * row["entrust_amount"]
        acc = c.execute("SELECT * FROM fund_account WHERE cust_id=?", (body.cust_id,)).fetchone()
        c.execute("UPDATE fund_account SET available_balance=?, frozen_amount=? WHERE cust_id=?",
                  (str(Decimal(acc["available_balance"]) + amount),
                   str(Decimal(acc["frozen_amount"]) - amount), body.cust_id))
    c.execute("UPDATE orders SET status='已撤' WHERE entrust_no=?", (body.entrust_no,))
    c.commit()
    c.close()
    return ok({"entrust_no": body.entrust_no, "status": "已撤"})


class AdminLoginIn(BaseModel):
    username: str
    password: str


@app.post("/api/admin/login")
def admin_login(body: AdminLoginIn, response: Response):
    """管理后台登录：cookie 会话（与用户端 token header 两种方式并存）。"""
    LOGIN_COUNTS["admin"] += 1
    if body.password != "admin123":
        return {"code": 1001, "message": "密码错误", "data": None}
    response.set_cookie("admin_session", f"mock-admin-{body.username}", httponly=True)
    return ok({"username": body.username, "role": "admin"})


@app.get("/api/admin/whoami")
def admin_whoami(admin_session: str = Cookie(default="")):
    if not admin_session.startswith("mock-admin-"):
        raise HTTPException(401, "未登录")
    return ok({"username": admin_session.removeprefix("mock-admin-"), "role": "admin"})


@app.get("/__stats")
def stats():
    return {"login_counts": dict(LOGIN_COUNTS)}
