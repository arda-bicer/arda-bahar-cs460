"""
Target API under test: a small "Users & Items" REST service built with FastAPI.

This service INTENTIONALLY contains bugs that violate its published contract
(see ``contract.yaml`` and ``BUGS.md``). It is the System Under Test (SUT) for
the LLM-based automated tester. Having a known set of injected defects gives us
ground truth so we can measure the tester's bug-detection rate.

Run standalone:
    uvicorn target_api.app:app --port 8000
"""
from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI(title="Users & Items API (buggy SUT)", version="1.0.0")

# In-memory data stores --------------------------------------------------------
USERS: dict[int, dict] = {
    1: {"id": 1, "name": "Ada Lovelace", "age": 28, "email": "ada@example.com"},
    2: {"id": 2, "name": "Alan Turing", "age": 41, "email": "alan@example.com"},
}
ITEMS: dict[int, dict] = {
    1: {"id": 1, "name": "Notebook", "price": 9.5},
    2: {"id": 2, "name": "Pen", "price": 1.2},
}
_next_user_id = 3
_next_item_id = 3


# Request models ---------------------------------------------------------------
class UserCreate(BaseModel):
    name: str
    age: int
    email: str


class ItemCreate(BaseModel):
    name: str
    price: float


# Endpoints --------------------------------------------------------------------
@app.get("/users")
def list_users(limit: int = Query(default=10, ge=1)):
    users = list(USERS.values())
    # BUG-08: the `limit` query parameter is ignored; the full list is always
    # returned. Contract promises at most `limit` items.
    return {"users": users, "count": len(users)}


@app.get("/users/{user_id}")
def get_user(user_id: int):
    user = USERS.get(user_id)
    # BUG-01: a missing user should return 404, but this returns 200 with a
    # null body instead.
    return user


@app.post("/users")
def create_user(payload: UserCreate):
    global _next_user_id
    # BUG-02: `age` is never validated; negative ages are accepted even though
    # the contract requires age >= 0.
    user = {
        "id": _next_user_id,
        "name": payload.name,
        "age": payload.age,
        "email": payload.email,
    }
    USERS[_next_user_id] = user
    _next_user_id += 1
    # BUG-03: creation returns 200 instead of the contract-mandated 201.
    return user


@app.delete("/users/{user_id}")
def delete_user(user_id: int):
    # BUG-05: deleting a non-existent user returns 200 instead of 404.
    USERS.pop(user_id, None)
    return {"deleted": user_id}


@app.get("/items")
def list_items():
    return {"items": list(ITEMS.values()), "count": len(ITEMS)}


@app.get("/items/{item_id}")
def get_item(item_id: int):
    # BUG-04: a missing guard for the boundary value 0 causes a division-by-zero
    # crash (HTTP 500) for the well-formed request GET /items/0. A robust handler
    # must never return 5xx for a syntactically valid request. This is a realistic
    # "zero handling" defect that boundary-value analysis (which always probes 0)
    # is designed to expose.
    discount_ratio = 100 / item_id  # noqa: F841  crashes when item_id == 0
    item = ITEMS.get(item_id)
    if item is None:
        return JSONResponse(status_code=404, content={"detail": "item not found"})
    return item


@app.post("/items")
def create_item(payload: ItemCreate):
    global _next_item_id
    # BUG-07: negative prices are accepted; contract requires price >= 0.
    item = {"id": _next_item_id, "name": payload.name, "price": payload.price}
    ITEMS[_next_item_id] = item
    _next_item_id += 1
    return JSONResponse(status_code=201, content=item)


@app.get("/search")
def search(q: Optional[str] = None):
    # BUG-06: `q` is required by the contract, but a missing `q` returns 200 with
    # an empty result instead of 422.
    if q is None:
        return {"results": []}
    results = [u for u in USERS.values() if q.lower() in u["name"].lower()]
    return {"results": results}
