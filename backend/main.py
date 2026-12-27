import json

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session, declarative_base
from sqlalchemy import Column, Integer, String, Float, Text, UniqueConstraint
from pydantic import BaseModel

from backend.ai_api import router as ai_router
from backend.database import get_db
from backend.models import Restaurant, Dish
from backend.token_api import router

app = FastAPI(title="Twiggy Genie API")

app.include_router(ai_router)
app.include_router(router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5501",
        "http://localhost:5501"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base = declarative_base()


# =========================
# DATABASE TABLES
# =========================

class CartItem(Base):
    __tablename__ = "genie_cart"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    dish_id = Column(String, nullable=False)
    name = Column(String)
    price = Column(Float)
    quantity = Column(Integer)

    __table_args__ = (
        UniqueConstraint("user_id", "dish_id"),
    )


class SavedOrder(Base):
    __tablename__ = "genie_orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False)
    items = Column(Text)
    total = Column(Float)
    status = Column(String)


# Create tables in existing SQLite database
_db = next(get_db())

try:
    Base.metadata.create_all(bind=_db.get_bind())
finally:
    _db.close()


# =========================
# REQUEST MODELS
# =========================

class CartRequest(BaseModel):
    user_id: int
    dish_id: str
    quantity: int = 1


class OrderRequest(BaseModel):
    user_id: int
    confirmed: bool = False


# =========================
# HELPER FUNCTIONS
# =========================

def get_user_cart(db, user_id):
    items = db.query(CartItem).filter(
        CartItem.user_id == user_id
    ).all()

    return {
        item.dish_id: {
            "name": item.name,
            "price": item.price,
            "quantity": item.quantity
        }
        for item in items
    }


def calculate_total(user_cart):
    return sum(
        item["price"] * item["quantity"]
        for item in user_cart.values()
    )


# Compatibility with existing MCP server
# Existing MCP code uses api.orders.get(order_id)
class OrderStore:

    def get(self, order_id, default=None):

        db = next(get_db())

        try:
            order = db.query(SavedOrder).filter(
                SavedOrder.id == order_id
            ).first()

            if not order:
                return default

            return {
                "user_id": order.user_id,
                "items": json.loads(order.items),
                "total": order.total,
                "status": order.status
            }

        finally:
            db.close()


orders = OrderStore()


# =========================
# HOME
# =========================

@app.get("/")
def home():
    return {
        "message": "Twiggy Genie Backend is running!",
        "storage": "SQLite shared cart and orders"
    }


# =========================
# RESTAURANTS
# =========================

@app.get("/restaurants")
def get_restaurants(
    city: str = "",
    cuisine: str = "",
    db: Session = Depends(get_db)
):

    query = db.query(Restaurant)

    if city:
        query = query.filter(
            Restaurant.city.ilike(f"%{city}%")
        )

    if cuisine:
        query = query.filter(
            Restaurant.cuisine.ilike(f"%{cuisine}%")
        )

    restaurants = query.all()

    return {
        "total": len(restaurants),
        "restaurants": [
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "rating": r.rating,
                "is_open": r.is_open
            }
            for r in restaurants
        ]
    }


# =========================
# MENU
# =========================

@app.get("/menu/{restaurant_id}")
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db)
):

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        return {"error": "Restaurant not found"}

    dishes = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    ).all()

    return {
        "restaurant": restaurant.name,
        "total_dishes": len(dishes),
        "menu": [
            {
                "id": d.id,
                "name": d.name,
                "price": d.price,
                "veg_type": d.veg_type,
                "spice_level": d.spice_level,
                "allergens": d.allergens
            }
            for d in dishes
        ]
    }


# =========================
# ADD TO CART
# =========================

@app.post("/cart/add")
def add_to_cart(
    item: CartRequest,
    db: Session = Depends(get_db)
):

    if item.quantity <= 0:
        return {"error": "Invalid quantity"}

    dish = db.query(Dish).filter(
        Dish.id == item.dish_id
    ).first()

    if not dish:
        return {"error": "Dish not found"}

    existing = db.query(CartItem).filter(
        CartItem.user_id == item.user_id,
        CartItem.dish_id == item.dish_id
    ).first()

    if existing:

        existing.quantity += item.quantity

    else:

        new_item = CartItem(
            user_id=item.user_id,
            dish_id=item.dish_id,
            name=dish.name,
            price=dish.price,
            quantity=item.quantity
        )

        db.add(new_item)

    db.commit()

    user_cart = get_user_cart(
        db,
        item.user_id
    )

    return {
        "message": "Dish added to cart",
        "cart": user_cart,
        "total": calculate_total(user_cart)
    }


# =========================
# VIEW CART
# =========================

@app.get("/cart/{user_id}")
def view_cart(
    user_id: int,
    db: Session = Depends(get_db)
):

    user_cart = get_user_cart(
        db,
        user_id
    )

    return {
        "user_id": user_id,
        "cart": user_cart,
        "total": calculate_total(user_cart)
    }


# =========================
# ORDER PREVIEW
# =========================

@app.get("/order/preview/{user_id}")
def preview_order(
    user_id: int,
    db: Session = Depends(get_db)
):

    user_cart = get_user_cart(
        db,
        user_id
    )

    if not user_cart:
        return {"error": "Cart is empty"}

    return {
        "cart": user_cart,
        "total": calculate_total(user_cart),
        "message": "Please confirm before placing order"
    }


# =========================
# PLACE ORDER
# =========================

@app.post("/order/place")
def place_order(
    item: OrderRequest,
    db: Session = Depends(get_db)
):

    user_cart = get_user_cart(
        db,
        item.user_id
    )

    if not user_cart:
        return {"error": "Cart is empty"}

    if not item.confirmed:
        return {
            "error": "Order confirmation required"
        }

    total = calculate_total(user_cart)

    if total > 2000:
        return {
            "error": "Order exceeds Rs.2000 safety limit"
        }

    new_order = SavedOrder(
        user_id=item.user_id,
        items=json.dumps(user_cart),
        total=total,
        status="placed"
    )

    db.add(new_order)

    db.query(CartItem).filter(
        CartItem.user_id == item.user_id
    ).delete()

    db.commit()

    db.refresh(new_order)

    return {
        "message": "Order placed successfully",
        "order_id": new_order.id,
        "total": total,
        "status": new_order.status
    }


# =========================
# TRACK ORDER
# =========================

@app.get("/order/track/{order_id}")
def track_order(
    order_id: int,
    db: Session = Depends(get_db)
):

    order = db.query(SavedOrder).filter(
        SavedOrder.id == order_id
    ).first()

    if not order:
        return {"error": "Order not found"}

    return {
        "order_id": order.id,
        "status": order.status,
        "total": order.total
    }


# =========================
# CANCEL ORDER
# =========================

@app.post("/order/cancel/{order_id}")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db)
):

    order = db.query(SavedOrder).filter(
        SavedOrder.id == order_id
    ).first()

    if not order:
        return {"error": "Order not found"}

    if order.status == "cancelled":
        return {"error": "Order already cancelled"}

    order.status = "cancelled"

    db.commit()

    return {
        "message": "Order cancelled successfully",
        "order_id": order.id,
        "status": order.status
    }