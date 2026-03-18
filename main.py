from fastapi import FastAPI, HTTPException, Query, Response
from pydantic import BaseModel, Field

app = FastAPI()

# -------------------------
# DATA
# -------------------------
menu = [
    {"id": 1, "name": "Margherita Pizza", "price": 299, "category": "Pizza", "is_available": True},
    {"id": 2, "name": "Veg Burger", "price": 149, "category": "Burger", "is_available": True},
    {"id": 3, "name": "Coke", "price": 50, "category": "Drink", "is_available": True},
    {"id": 4, "name": "Brownie", "price": 120, "category": "Dessert", "is_available": False},
    {"id": 5, "name": "Pepperoni Pizza", "price": 399, "category": "Pizza", "is_available": True},
    {"id": 6, "name": "Fries", "price": 99, "category": "Snack", "is_available": True},
]

orders = []
cart = []
order_counter = 1

# -------------------------
# HELPERS
# -------------------------
def find_menu_item(item_id):
    for item in menu:
        if item["id"] == item_id:
            return item
    return None

def calculate_bill(price, quantity, order_type="delivery"):
    total = price * quantity
    if order_type == "delivery":
        total += 30
    return total

# -------------------------
# DAY 1
# -------------------------
@app.get("/")
def home():
    return {"message": "Welcome to QuickBite Food Delivery"}

@app.get("/menu")
def get_menu():
    return {"items": menu, "total": len(menu)}

@app.get("/menu/summary")
def summary():
    available = [m for m in menu if m["is_available"]]
    return {
        "total": len(menu),
        "available": len(available),
        "unavailable": len(menu) - len(available),
        "categories": list(set(m["category"] for m in menu))
    }

# ✅ FIXED ORDER (IMPORTANT)
@app.get("/menu/filter")
def filter_menu(category: str = None, max_price: int = None, is_available: bool = None):
    result = menu

    if category is not None:
        result = [m for m in result if m["category"] == category]

    if max_price is not None:
        result = [m for m in result if m["price"] <= max_price]

    if is_available is not None:
        result = [m for m in result if m["is_available"] == is_available]

    return {"items": result, "count": len(result)}

@app.get("/menu/search")
def search(keyword: str):
    result = [m for m in menu if keyword.lower() in m["name"].lower() or keyword.lower() in m["category"].lower()]
    return {"results": result, "total": len(result)}

@app.get("/menu/sort")
def sort(sort_by: str = "price", order: str = "asc"):
    if sort_by not in ["price", "name", "category"]:
        raise HTTPException(400, "Invalid field")

    sorted_list = sorted(menu, key=lambda x: x[sort_by], reverse=(order == "desc"))
    return sorted_list

@app.get("/menu/page")
def paginate(page: int = 1, limit: int = 3):
    start = (page - 1) * limit
    total = len(menu)
    return {
        "page": page,
        "total_pages": -(-total // limit),
        "items": menu[start:start + limit]
    }

@app.get("/menu/browse")
def browse(keyword: str = None, sort_by: str = "price", order: str = "asc", page: int = 1, limit: int = 4):
    result = menu

    if keyword:
        result = [m for m in result if keyword.lower() in m["name"].lower()]

    result = sorted(result, key=lambda x: x[sort_by], reverse=(order == "desc"))

    start = (page - 1) * limit
    return {
        "items": result[start:start + limit],
        "total": len(result)
    }

# 👇 KEEP THIS LAST
@app.get("/menu/{item_id}")
def get_item(item_id: int):
    item = find_menu_item(item_id)
    if not item:
        return {"error": "Item not found"}
    return item

@app.get("/orders")
def get_orders():
    return {"orders": orders, "total_orders": len(orders)}

# -------------------------
# POST + Pydantic
# -------------------------
class OrderRequest(BaseModel):
    customer_name: str = Field(min_length=2)
    item_id: int
    quantity: int = Field(gt=0, le=20)
    delivery_address: str = Field(min_length=5)
    order_type: str = "delivery"

@app.post("/orders")
def create_order(data: OrderRequest):
    global order_counter

    item = find_menu_item(data.item_id)
    if not item:
        raise HTTPException(404, "Item not found")

    if not item["is_available"]:
        raise HTTPException(400, "Item not available")

    total = calculate_bill(item["price"], data.quantity, data.order_type)

    order = {
        "order_id": order_counter,
        "customer": data.customer_name,
        "item": item["name"],
        "quantity": data.quantity,
        "total_price": total
    }

    orders.append(order)
    order_counter += 1

    return {"message": "Order placed", "order": order}

# -------------------------
# CRUD
# -------------------------
class NewItem(BaseModel):
    name: str
    price: int
    category: str
    is_available: bool = True

@app.post("/menu")
def add_item(item: NewItem, response: Response):
    new_id = len(menu) + 1
    new_item = {"id": new_id, **item.dict()}
    menu.append(new_item)
    response.status_code = 201
    return new_item

@app.put("/menu/{item_id}")
def update_item(item_id: int, price: int = None, is_available: bool = None):
    item = find_menu_item(item_id)
    if not item:
        raise HTTPException(404, "Item not found")

    if price is not None:
        item["price"] = price

    if is_available is not None:
        item["is_available"] = is_available

    return {"message": "Updated", "item": item}

@app.delete("/menu/{item_id}")
def delete_item(item_id: int):
    item = find_menu_item(item_id)
    if not item:
        raise HTTPException(404, "Item not found")

    menu.remove(item)
    return {"message": f"{item['name']} deleted"}

# -------------------------
# CART
# -------------------------
@app.post("/cart/add")
def add_to_cart(item_id: int, quantity: int = 1):
    item = find_menu_item(item_id)

    if not item:
        raise HTTPException(404, "Item not found")

    if not item["is_available"]:
        raise HTTPException(400, "Item unavailable")

    for c in cart:
        if c["item_id"] == item_id:
            c["quantity"] += quantity
            return {"message": "Cart updated", "cart": c}

    new = {"item_id": item_id, "name": item["name"], "quantity": quantity, "price": item["price"]}
    cart.append(new)

    return {"message": "Added to cart", "cart": new}

@app.get("/cart")
def view_cart():
    total = sum(c["price"] * c["quantity"] for c in cart)
    return {"cart": cart, "grand_total": total}

@app.delete("/cart/{item_id}")
def remove_cart(item_id: int):
    for c in cart:
        if c["item_id"] == item_id:
            cart.remove(c)
            return {"message": "Removed"}
    raise HTTPException(404, "Not in cart")

class Checkout(BaseModel):
    customer_name: str
    delivery_address: str

@app.post("/cart/checkout")
def checkout(data: Checkout):
    global order_counter

    if not cart:
        raise HTTPException(400, "Cart empty")

    placed = []
    total = 0

    for c in cart:
        order = {
            "order_id": order_counter,
            "customer": data.customer_name,
            "item": c["name"],
            "quantity": c["quantity"],
            "total_price": c["price"] * c["quantity"]
        }
        orders.append(order)
        placed.append(order)
        total += order["total_price"]
        order_counter += 1

    cart.clear()

    return {"message": "Checkout successful", "orders": placed, "total": total}