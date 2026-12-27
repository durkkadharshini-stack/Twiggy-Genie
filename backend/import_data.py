import json
from pathlib import Path

from backend.database import Base, engine, SessionLocal
from backend.models import Restaurant, Dish


def import_data():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    data_path = Path(__file__).resolve().parent.parent / "data"

    try:
        with open(
            data_path / "restaurants.json",
            encoding="utf-8"
        ) as file:
            restaurants = json.load(file)

        with open(
            data_path / "dishes.json",
            encoding="utf-8"
        ) as file:
            dishes = json.load(file)

        for item in restaurants:
            existing = db.get(Restaurant, item["id"])

            if not existing:
                db.add(Restaurant(**item))

        db.flush()

        for item in dishes:
            existing = db.get(Dish, item["id"])

            if not existing:
                db.add(
                    Dish(
                        id=item["id"],
                        restaurant_id=item["restaurant_id"],
                        name=item["name"],
                        veg_type=item["veg_type"],
                        jain_friendly=item["jain_friendly"],
                        spice_level=item["spice_level"],
                        allergens=json.dumps(item["allergens"]),
                        price=item["price"],
                        prep_minutes=item["prep_minutes"],
                        rating=item["rating"]
                    )
                )

        db.commit()

        print("Database imported successfully!")
        print("Restaurants:", db.query(Restaurant).count())
        print("Dishes:", db.query(Dish).count())

    except Exception as e:
        db.rollback()
        print("Error:", e)

    finally:
        db.close()


if __name__ == "__main__":
    import_data()