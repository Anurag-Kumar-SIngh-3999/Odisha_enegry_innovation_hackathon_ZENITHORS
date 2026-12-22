"""Development-only database seeding.

Creates 1,100 clearly identified synthetic demonstration meters.
Meter-reading values are not created by this Stage 3 seed.
"""
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(backend_dir))

from app.database.connection import SessionLocal
from app.database.base import Base
from app.database.connection import engine
from app.models.entities import Feeder, Meter


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        feeders = []
        for index in range(1, 5):
            feeder = db.query(Feeder).filter(Feeder.feeder_code == f"FD-{index:02d}").first()
            if feeder is None:
                feeder = Feeder(feeder_code=f"FD-{index:02d}", name=f"Synthetic Feeder {index}", location="Synthetic pilot")
                db.add(feeder)
                db.flush()
            feeders.append(feeder)

        categories = ("Residential", "Residential", "Residential", "Commercial", "Industrial", "Agricultural")
        for index in range(1, 1101):
            meter_id = f"GW-{index:04d}"
            if db.query(Meter).filter(Meter.meter_id == meter_id).first():
                continue
            db.add(Meter(
                meter_id=meter_id,
                feeder_id=feeders[(index - 1) % len(feeders)].id,
                consumer_category=categories[(index - 1) % len(categories)],
                location="Synthetic demonstration location",
                status="active",
            ))
        db.commit()
        print("Seeded 1,100 synthetic demonstration meters.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
