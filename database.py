from sqlalchemy import create_engine, Column, Integer, String, ForeignKey, DateTime, Text, Float
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime
import sqlite3
import os

# ---------------- DATABASE CONFIGURATION ----------------
DATABASE_URL = "sqlite:///foodconnect.db"
engine = create_engine(DATABASE_URL, echo=True)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


# ---------------- MODELS ----------------

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True, nullable=False)
    password = Column(String, nullable=True)
    role = Column(String, nullable=False)
    profile_image = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    location = Column(String, nullable=True)
    bio = Column(String, nullable=True)
    language = Column(String, nullable=True)
    last_latitude = Column(Float, nullable=True)
    last_longitude = Column(Float, nullable=True)
    last_seen = Column(DateTime, nullable=True)

    donor_profile = relationship("Donor", back_populates="user", uselist=False)
    volunteer_profile = relationship("Volunteer", back_populates="user", uselist=False)
    ngo_profile = relationship("NGO", back_populates="user", uselist=False)
    notifications = relationship("Notification", back_populates="user")
    achievements = relationship("Achievement", back_populates="user")
    ratings = relationship("Rating", back_populates="user")


class Donor(Base):
    __tablename__ = "donors"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    contact = Column(String, nullable=True)
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)

    user = relationship("User", back_populates="donor_profile")
    deliveries = relationship("DeliveryHistory", back_populates="donor")


class Volunteer(Base):
    __tablename__ = "volunteers"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    contact = Column(String, nullable=True)
    vehicle_type = Column(String, nullable=True)
    vehicle_number = Column(String, nullable=True)
    aadhar_number = Column(String, nullable=True)
    last_latitude = Column(Float, nullable=True)
    last_longitude = Column(Float, nullable=True)
    last_seen = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="volunteer_profile")


class NGO(Base):
    __tablename__ = "ngos"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    contact = Column(String, nullable=True)
    location = Column(String, nullable=True)
    required_food = Column(String, nullable=True)
    people_count = Column(Integer, nullable=True)

    user = relationship("User", back_populates="ngo_profile")


class DeliveryHistory(Base):
    __tablename__ = "delivery_history"

    id = Column(Integer, primary_key=True)
    donor_id = Column(Integer, ForeignKey("donors.id"), nullable=False)
    food_type = Column(String, nullable=False)
    quantity = Column(String, nullable=False)
    location = Column(String, nullable=False)
    pickup_time = Column(String, nullable=False)
    notes = Column(Text, nullable=True)
    status = Column(String, default="Pending")
    assigned_to = Column(String, nullable=True)

    # ---------------- AI SELLING FEATURE ----------------
    predicted_price = Column(Float, nullable=True)  # AI generated price
    is_for_sale = Column(Integer, default=0)        # 0 = donation, 1 = selling
    payment_status = Column(String, default="Not Paid")  # Paid, Not Paid, Completed
    # -----------------------------------------------------

    donor = relationship("Donor", back_populates="deliveries")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    role = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="notifications")


class Invitation(Base):
    __tablename__ = "invitations"

    id = Column(Integer, primary_key=True)
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    receiver_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    message = Column(Text, nullable=True)
    status = Column(String, default="Pending")
    created_at = Column(DateTime, default=datetime.utcnow)


class Achievement(Base):
    __tablename__ = "achievements"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="achievements")


class Rating(Base):
    __tablename__ = "ratings"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    score = Column(Integer, nullable=False)
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="ratings")


class PovertyArea(Base):
    __tablename__ = "poverty_areas"

    id = Column(Integer, primary_key=True, index=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    poverty_score = Column(Float, default=0.0)


# ---------------- DATABASE MIGRATION SUPPORT ----------------
def safe_add_column(table, column, type_sql):
    """Add a column if it doesn't exist (SQLite only)."""
    conn = sqlite3.connect("foodconnect.db")
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table})")
    columns = [c[1] for c in cur.fetchall()]

    if column not in columns:
        print(f"[DB UPDATE] Adding missing column: {table}.{column}")
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {type_sql}")
        conn.commit()

    conn.close()


def migrate_database():
    # Users table
    safe_add_column("users", "last_latitude", "REAL")
    safe_add_column("users", "last_longitude", "REAL")

    # Donors table
    safe_add_column("donors", "lat", "REAL")
    safe_add_column("donors", "lng", "REAL")

    # Delivery history table
    safe_add_column("delivery_history", "notes", "TEXT")
    safe_add_column("delivery_history", "predicted_price", "REAL")
    safe_add_column("delivery_history", "is_for_sale", "INTEGER")
    safe_add_column("delivery_history", "payment_status", "TEXT")


# ---------------- UTILITY FUNCTIONS ----------------
def get_user_by_username(username: str):
    """Fetch a user safely, closing the session properly."""
    session = SessionLocal()
    try:
        user = session.query(User).filter_by(username=username).first()
        return user
    finally:
        session.close()


# ---------------- INITIALIZE DATABASE ----------------
def init_db():
    Base.metadata.create_all(bind=engine)
    migrate_database()
    print("Database synced successfully!")


def create_admin_user():
    from werkzeug.security import generate_password_hash
    session = SessionLocal()
    try:
        if not session.query(User).filter_by(username="admin").first():
            admin = User(
                username="admin",
                password=generate_password_hash("admin123"),
                role="admin"
            )
            session.add(admin)
            session.commit()
            print("✅ Admin user created: username=admin, password=admin123")
    finally:
        session.close()


# ---------------- MAIN ----------------
if __name__ == "__main__":
    init_db()
    create_admin_user()
