import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, session, flash, jsonify, url_for
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func

import json
import joblib
import numpy as np
import pandas as pd

# ---------------- Database Models ----------------
from database import (
    SessionLocal, User, Volunteer, Donor, NGO, DeliveryHistory,
    Invitation, Achievement, Rating, Notification
)

# ---------- CONFIG ----------
app = Flask(__name__)
app.secret_key = "FOODCONNECT_SECRET_KEY"

UPLOAD_FOLDER = os.path.join("static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ---------- DB ----------
db = SessionLocal()

# ---------- HELPERS ----------
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def save_profile_image(file, user_id):
    if not file or file.filename == "":
        return None
    if not allowed_file(file.filename):
        return None
    ext = file.filename.rsplit(".", 1)[1].lower()
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    filename = secure_filename(f"user_{user_id}_{timestamp}.{ext}")
    file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
    return filename

def add_notification(user_id, role, message):
    db_session = SessionLocal()
    note = Notification(user_id=user_id, role=role, message=message, created_at=datetime.utcnow())
    db_session.add(note)
    db_session.commit()
    db_session.close()

# ---------- SAFE USER HELPER ----------
def get_logged_in_user():
    if "username" not in session:
        return None
    user = db.query(User).filter_by(username=session["username"]).first()
    return user

# ----------------- Load AI Hunger Model -----------------
model_path = "trichy_hunger_model.pkl"
if os.path.exists(model_path):
    try:
        hunger_model = joblib.load(model_path)
    except Exception as e:
        hunger_model = None
        print("Warning: failed to load model:", e)
else:
    hunger_model = None
    print("Warning: trichy_hunger_model.pkl not found!")

# ----------------- ADMIN AUTO-CREATE -----------------
def ensure_admin_exists():
    try:
        admin = db.query(User).filter_by(username="admin", role="admin").first()
        if not admin:
            admin_pw = generate_password_hash("admin123")
            admin = User(username="admin", password=admin_pw, role="admin")
            db.add(admin)
            db.commit()
            print("✅ Admin user created (username=admin, password=admin123)")
    except Exception as e:
        print("Error ensuring admin user:", e)

ensure_admin_exists()

# ---------- DECORATORS ----------
from functools import wraps

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin access only!", "error")
            return redirect("/login")
        return f(*args, **kwargs)
    return decorated

# ---------- ROUTES ----------
@app.route("/")
def landing():
    if "username" in session:
        if session.get("role") == "admin":
            return redirect("/admin/dashboard")
        return redirect("/home")
    return render_template("landing.html")

# ---------- USER + ADMIN LOGIN ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if "username" in session:
        if session.get("role") == "admin":
            return redirect("/admin/dashboard")
        return redirect("/home")

    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        role = request.form.get("role", "").strip()

        if role == "admin":
            admin_user = db.query(User).filter_by(username="admin", role="admin").first()
            if admin_user and check_password_hash(admin_user.password, password):
                session["username"] = admin_user.username
                session["role"] = "admin"
                session["user_id"] = admin_user.id
                session["logged_in"] = True
                return redirect("/admin/dashboard")
            error = "Invalid admin credentials"
            return render_template("login.html", error=error)

        user = db.query(User).filter_by(username=username, role=role).first()
        if user and user.password and check_password_hash(user.password, password):
            session["username"] = user.username
            session["role"] = user.role
            session["user_id"] = user.id
            session["logged_in"] = True
            return redirect("/home")

        error = "Invalid credentials or role"

    return render_template("login.html", error=error)

# ---------- USER REGISTRATION ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    error = None
    success = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "").strip()

        if db.query(User).filter_by(username=username).first():
            error = "Username already exists"
        else:
            hashed_pw = generate_password_hash(password)
            user = User(username=username, password=hashed_pw, role=role)
            db.add(user)
            db.commit()

            if role == "donor":
                db.add(Donor(user_id=user.id, contact=""))
            elif role == "ngo":
                db.add(NGO(user_id=user.id))
            elif role == "volunteer":
                db.add(Volunteer(
                    user_id=user.id,
                    contact=request.form.get("contact", ""),
                    vehicle_type=request.form.get("vehicle_type", ""),
                    vehicle_number=request.form.get("vehicle_number", ""),
                    aadhar_number=request.form.get("aadhar_number", "")
                ))
            db.commit()
            success = "Account created successfully! Please login."

    return render_template("register.html", error=error, success=success)

# ---------- USER LOGOUT ----------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ---------- Chatbot ----------
import requests

@app.route("/chatbot", methods=["POST"])
def chatbot():
    user_message = request.json.get("message", "")

    if not user_message.strip():
        return jsonify({"reply": "Please type a message."})

    url = "https://api.groq.com/openai/v1/chat/completions"

    payload = {
        "model": "llama-3.1-8b-instant",
        "messages": [
            {"role": "system", "content": "You are FoodConnect AI Assistant. You help users with food donation, volunteer guidance, location info, NGO support and hunger solutions."},
            {"role": "user", "content": user_message}
        ]
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer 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"
    }

    response = requests.post(url, json=payload, headers=headers)
    data = response.json()

    try:
        ai_reply = data["choices"][0]["message"]["content"]
    except:
        ai_reply = "Error: AI could not respond."

    return jsonify({"reply": ai_reply})

# ---------- ADMIN DASHBOARD ----------
@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    total_users = db.query(User).count()
    donors = db.query(User).filter_by(role="donor").all()
    ngos = db.query(User).filter_by(role="ngo").all()
    volunteers = db.query(User).filter_by(role="volunteer").all()

    return render_template(
        "admin.html",
        total_users=total_users,
        donors=donors,
        ngos=ngos,
        volunteers=volunteers
    )

@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect("/login")

# ---------- USER HOME ----------
@app.route("/home")
@login_required
def home():
    user = get_logged_in_user()
    if not user:
        flash("User not found. Please login again.")
        return redirect("/login")
    if user.role == "admin":
        return redirect("/admin/dashboard")
    return render_template("home.html", username=user.username, top_givers=[])

# ---------- USER PROFILE ----------
@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = get_logged_in_user()
    if not user:
        flash("User not found. Please login again.")
        return redirect("/login")

    volunteer = db.query(Volunteer).filter_by(user_id=user.id).first() if user else None

    if request.method == "POST":
        new_username = request.form.get("username")
        if new_username:
            user.username = new_username
            session["username"] = new_username

        new_pass = request.form.get("new_password")
        confirm_pass = request.form.get("confirm_password")
        if new_pass:
            if new_pass != confirm_pass:
                flash("Passwords do not match", "error")
                return redirect("/profile")
            user.password = generate_password_hash(new_pass)

        file = request.files.get("profile_image")
        if file and allowed_file(file.filename):
            filename = save_profile_image(file, user.id)
            if filename:
                setattr(user, "profile_image", filename)

        if volunteer:
            volunteer.contact = request.form.get("contact", volunteer.contact)
            volunteer.vehicle_type = request.form.get("vehicle_type", volunteer.vehicle_type)
            volunteer.vehicle_number = request.form.get("vehicle_number", volunteer.vehicle_number)
            volunteer.aadhar_number = request.form.get("aadhar_number", volunteer.aadhar_number)
            db.add(volunteer)

        db.add(user)
        db.commit()
        flash("Profile updated successfully", "success")
        return redirect("/profile")

    return render_template("profile.html", user=user, volunteer=volunteer)

# ---------- DONOR DASHBOARD ----------
@app.route("/donor")
def donor_redirect():
    return redirect("/donate")

@app.route("/donate", methods=["GET", "POST"])
@login_required
def donate_food():
    user = get_logged_in_user()
    if not user:
        flash("User not found. Please login again.")
        return redirect("/login")

    if user.role != "donor":
        return "Access Denied: Only donors can donate food", 403

    donor = db.query(Donor).filter_by(user_id=user.id).first()
    if not donor:
        donor = Donor(user_id=user.id)
        db.add(donor)
        db.commit()

    donations = db.query(DeliveryHistory).filter_by(donor_id=donor.id).order_by(DeliveryHistory.id.desc()).all()

    top_givers = db.query(
        User.username,
        func.count(DeliveryHistory.id).label("total")
    ).join(Donor, User.id == Donor.user_id)\
     .join(DeliveryHistory, Donor.id == DeliveryHistory.donor_id)\
     .group_by(User.username)\
     .order_by(func.count(DeliveryHistory.id).desc())\
     .limit(3).all()

    if request.method == "POST":
        contact = request.form.get("contact")
        if contact:
            donor.contact = contact
            db.commit()

        new_donation = DeliveryHistory(
            donor_id=donor.id,
            food_type=request.form["food_type"],
            quantity=request.form["quantity"],
            location=request.form["location"],
            pickup_time=request.form["pickup_time"],
            notes=request.form.get("notes", ""),
            status="Pending"
        )
        db.add(new_donation)
        db.commit()

        # Save donor GPS if included
        lat = request.form.get("pickup_lat")
        lon = request.form.get("pickup_lng")
        if lat and lon:
            donor.lat = float(lat)
            donor.lng = float(lon)
            db.add(donor)
            db.commit()

        # Notify volunteers and NGOs
        volunteers = db.query(Volunteer).all()
        for v in volunteers:
            add_notification(v.user_id, "volunteer",
                             f"Donor {user.username} donated {new_donation.food_type} ({new_donation.quantity}).")
        ngos = db.query(NGO).all()
        for n in ngos:
            add_notification(n.user_id, "ngo",
                             f"New food available at {new_donation.location} from donor {user.username}.")

        donations = db.query(DeliveryHistory).filter_by(donor_id=donor.id).order_by(DeliveryHistory.id.desc()).all()
        return render_template("donor.html", donor=donor, donations=donations,
                               success="Donation submitted successfully!", top_givers=top_givers)

    return render_template("donor.html", donor=donor, donations=donations, top_givers=top_givers)

# ---------- VOLUNTEER DASHBOARD ----------
@app.route("/volunteer", methods=["GET", "POST"])
@login_required
def volunteer_view():
    user = get_logged_in_user()
    if not user:
        flash("User not found", "error")
        return redirect("/login")

    # Ensure volunteer profile exists
    volunteer = db.query(Volunteer).filter_by(user_id=user.id).first()
    if not volunteer:
        volunteer = Volunteer(user_id=user.id)
        db.add(volunteer)
        db.commit()

    volunteer_username = user.username

    if request.method == "POST":
        food_id = request.form.get("food_id")
        if not food_id:
            flash("No donation selected.", "error")
            return redirect("/volunteer")

        pickup = db.query(DeliveryHistory).filter_by(id=food_id).first()
        if not pickup:
            flash("Donation not found.", "error")
            return redirect("/volunteer")
        if pickup.assigned_to:
            flash("This pickup is already taken.", "warning")
            return redirect("/volunteer")

        pickup.assigned_to = volunteer_username
        pickup.status = "Assigned"
        db.add(pickup)
        db.commit()

        donor = db.query(Donor).filter_by(id=pickup.donor_id).first()
        if donor:
            add_notification(donor.user_id, "donor",
                             f"Volunteer {volunteer_username} accepted your food pickup.")

        flash("Pickup successfully assigned!", "success")
        return redirect("/volunteer")

    # Handle marking delivery as complete
    deliver_id = request.args.get("deliver_id")
    if deliver_id:
        delivery = db.query(DeliveryHistory).filter_by(id=deliver_id).first()
        if delivery and delivery.assigned_to == volunteer_username:
            delivery.status = "Delivered"
            db.add(delivery)
            db.commit()

            donor = db.query(Donor).filter_by(id=delivery.donor_id).first()
            if donor:
                add_notification(donor.user_id, "donor",
                                 f"Your donation was delivered by {volunteer_username}.")

            flash("Delivery marked as completed!", "success")
        else:
            flash("You are not authorized to mark this delivery.", "error")
        return redirect("/volunteer")

    available_foods = db.query(DeliveryHistory).filter(
        DeliveryHistory.status == "Pending",
        DeliveryHistory.assigned_to == None
    ).order_by(DeliveryHistory.id.desc()).all()

    assigned = db.query(DeliveryHistory).filter_by(
        assigned_to=volunteer_username
    ).order_by(DeliveryHistory.id.desc()).all()

    return render_template(
        "volunteer.html",
        foods=available_foods,
        assigned=assigned,
        username=volunteer_username
    )

# ---------- API ENDPOINTS ----------
@app.route("/api/new_donations")
def api_new_donations():
    foods = db.query(DeliveryHistory).filter(
        DeliveryHistory.status == "Pending",
        DeliveryHistory.assigned_to == None
    ).order_by(DeliveryHistory.id.desc()).all()

    result = []
    for f in foods:
        donor = db.query(Donor).filter_by(id=f.donor_id).first()
        result.append({
            "id": f.id,
            "food_type": f.food_type,
            "quantity": f.quantity,
            "location": f.location,
            "pickup_time": f.pickup_time,
            "donor_contact": donor.contact if donor else "N/A",
            "donor_lat": getattr(donor, "lat", None),
            "donor_lng": getattr(donor, "lng", None)
        })

    return jsonify({"foods": result})

@app.route("/update_gps", methods=["POST"])
def update_gps():
    user = get_logged_in_user()
    if not user:
        return "Unauthorized", 403

    data = request.get_json()
    lat = data.get("latitude")
    lon = data.get("longitude")

    if user:
        setattr(user, "gps_lat", lat)
        setattr(user, "gps_lon", lon)
        db.commit()

    return jsonify({"status": "updated"})

# ---------- AI Hunger Heatmap ----------
TRICHY_COORDS = [
    {"lat": 10.7905, "lng": 78.7048},
    {"lat": 10.7930, "lng": 78.7080},
    {"lat": 10.7880, "lng": 78.7010},
    {"lat": 10.7850, "lng": 78.7100},
    {"lat": 10.7920, "lng": 78.7060},
    {"lat": 10.7875, "lng": 78.7030},
]

@app.route("/ai/hunger_scores")
def ai_hunger_scores():
    result = []
    for coord in TRICHY_COORDS:
        df = pd.DataFrame([{
            "deliveries_count": 5,
            "high_hunger_reports": 2,
            "more_people_reports": 1,
            "population_density": 1000,
            "low_income_score": 0.6,
            "donor_frequency": 3
        }])
        hunger_score = float(hunger_model.predict(df)[0])
        hunger_score = max(0, min(10, hunger_score))
        result.append({
            "lat": coord["lat"],
            "lng": coord["lng"],
            "hunger_score": hunger_score
        })
    return jsonify(result)

# Load model and encoders
model = joblib.load("price_model.joblib")
encoders = joblib.load("price_encoders.joblib")

# ---------- SELL FOOD WITH AI PRICE PREDICTION ----------
@app.route("/sell_food", methods=["GET", "POST"])
@login_required
def sell_food():
    user = get_logged_in_user()
    if not user or user.role != "donor":
        flash("Only donors can sell food.", "error")
        return redirect("/home")

    donor = db.query(Donor).filter_by(user_id=user.id).first()
    if not donor:
        donor = Donor(user_id=user.id)
        db.add(donor)
        db.commit()

    recommended_price = None
    latest_delivery = db.query(DeliveryHistory).filter_by(donor_id=donor.id).order_by(DeliveryHistory.id.desc()).first()
    delivery_status = latest_delivery.status if latest_delivery else None

    if request.method == "POST" and "foodType" in request.form:
        try:
            food_type = request.form["foodType"]
            quantity = float(request.form["quantity"])
            freshness = float(request.form["freshnessHours"])
            shelf_life = float(request.form["shelfLifeHours"])
            demand = request.form["demandLevel"]
            day_type = request.form["dayType"]
            category = request.form["category"]

            df = pd.DataFrame({
                "FoodType": [food_type],
                "Quantity": [quantity],
                "FreshnessHours": [freshness],
                "ShelfLifeHours": [shelf_life],
                "DemandLevel": [demand],
                "DayType": [day_type],
                "Category": [category],
                "PrevPrice": [0]
            })

            for col in ["FoodType", "DemandLevel", "DayType", "Category"]:
                le = encoders[col]
                if df[col][0] not in le.classes_:
                    flash(f"Invalid {col} value: {df[col][0]}", "danger")
                    return render_template("sell_food.html", recommended_price=None, delivery_status=delivery_status)
                df[col] = le.transform(df[col])

            recommended_price = round(model.predict(df)[0], 2)
        except Exception as e:
            flash(f"Error predicting price: {str(e)}", "danger")

    return render_template("sell_food.html", recommended_price=recommended_price, delivery_status=delivery_status)

@app.route("/sell_food_confirm", methods=["POST"])
@login_required
def sell_food_confirm():
    user = get_logged_in_user()
    if not user or user.role != "donor":
        flash("Unauthorized", "error")
        return redirect("/home")

    donor = db.query(Donor).filter_by(user_id=user.id).first()
    if not donor:
        flash("Donor profile not found", "error")
        return redirect("/sell_food")

    try:
        new_delivery = DeliveryHistory(
            donor_id=donor.id,
            food_type=request.form["food_type"],
            quantity=request.form["quantity"],
            location=donor.location or "Unknown",
            pickup_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            predicted_price=float(request.form["predicted_price"]),
            status="Waiting for NGO Approval",
            is_for_sale=1
        )
        db.add(new_delivery)
        db.commit()
        flash("Food listed for sale successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error selling food: {str(e)}", "danger")

    return redirect(url_for("sell_food"))

# ---------- DELIVERY STATUS ----------
@app.route("/delivery_status/<int:donor_id>", methods=["GET"])
def delivery_status(donor_id):
    latest_delivery = db.query(DeliveryHistory).filter_by(donor_id=donor_id).order_by(DeliveryHistory.id.desc()).first()
    if latest_delivery:
        return jsonify({"status": latest_delivery.status})
    return jsonify({"status": "No deliveries yet"})

# ---------- NGO DASHBOARD ----------
@app.route("/ngo", methods=["GET", "POST"])
@login_required
def ngo_view():
    user = get_logged_in_user()
    if not user:
        flash("User not found", "error")
        return redirect("/login")
    ngo = db.query(NGO).filter_by(user_id=user.id).first()
    if not ngo:
        ngo = NGO(user_id=user.id)
        db.add(ngo)
        db.commit()

    donations = db.query(DeliveryHistory).filter(
        DeliveryHistory.status == "Pending"
    ).order_by(DeliveryHistory.id.desc()).all()

    return render_template("ngo.html", donations=donations)

# ---------- RUN APP ----------
if __name__ == "__main__":
    app.run(debug=True)
