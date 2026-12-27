from sqlalchemy import Column, Integer, String, Float, Boolean
from .database import Base


class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String, primary_key=True)
    name = Column(String)
    city = Column(String)
    cuisine = Column(String)
    description = Column(String)
    lat = Column(Float)
    lng = Column(Float)
    rating = Column(Float)
    open_hours = Column(String)
    is_open = Column(Boolean)
    price_band = Column(Integer)


class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String, primary_key=True)
    restaurant_id = Column(String)
    name = Column(String)
    veg_type = Column(String)
    jain_friendly = Column(Boolean)
    spice_level = Column(Integer)
    allergens = Column(String)
    price = Column(Float)
    prep_minutes = Column(Integer)
    rating = Column(Float)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String, unique=True)
    password = Column(String)
    diet = Column(String, default="none")
    allergies = Column(String, default="")
    city = Column(String, default="")


class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer)
    dish_id = Column(String)
    quantity = Column(Integer, default=1)


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer)
    items = Column(String)
    total = Column(Float)
    status = Column(String, default="placed")