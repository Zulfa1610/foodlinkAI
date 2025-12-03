# crud.py
from database import SessionLocal, User, Donor, NGO, SocialWorker, DeliveryHistory
from sqlalchemy.orm import Session
from datetime import datetime

# ------------------- DB SESSION HANDLER -------------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------- USER CRUD -------------------------
def create_user(db: Session, username, password, role):
    user = User(username=username, password=password, role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_user(db: Session, username, password, role):
    return db.query(User).filter(
        User.username == username,
        User.password == password,
        User.role == role
    ).first()


# ---------------------- DONOR CRUD -------------------------
def create_donor_food(db: Session, name, contact, location, food_type, quantity, pickup_time):
    entry = Donor(
        name=name,
        contact=contact,
        location=location,
        food_type=food_type,
        quantity=quantity,
        pickup_time=pickup_time,
        status="Available",
        delivery_status="Pending",
        assigned_to=None
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def list_all_available_food(db: Session):
    return db.query(Donor).filter(Donor.delivery_status == "Pending").all()


def assign_food_to_volunteer(db: Session, food_id, volunteer_name):
    entry = db.query(Donor).filter(Donor.id == food_id).first()
    if entry and entry.assigned_to is None:
        entry.assigned_to = volunteer_name
        entry.delivery_status = "Assigned"
        db.commit()
        return entry
    return None


def mark_food_delivered(db: Session, food_id, volunteer_name):
    entry = db.query(Donor).filter(Donor.id == food_id).first()
    if entry:
        entry.delivery_status = "Delivered"
        history = DeliveryHistory(food_id=food_id, volunteer=volunteer_name)
        db.add(history)
        db.commit()
        return entry
    return None


# ------------------------- NGO CRUD -------------------------
def create_ngo_requirement(db: Session, name, contact, location, required_food, people_count):
    req = NGO(
        name=name,
        contact=contact,
        location=location,
        required_food=required_food,
        people_count=people_count
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


# -------------------- DELIVERY HISTORY CRUD --------------------
def get_delivery_history(db: Session):
    return db.query(DeliveryHistory).order_by(
        DeliveryHistory.delivered_time.desc()
    ).all()
