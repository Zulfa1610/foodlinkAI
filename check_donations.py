from database import SessionLocal, DeliveryHistory, Donor, User

db = SessionLocal()

print("\n--- USERS ---")
for u in db.query(User).all():
    print(u.id, u.username, u.role)

print("\n--- DONORS ---")
for d in db.query(Donor).all():
    print(d.id, d.user_id, d.contact)

print("\n--- DELIVERY HISTORY ---")
for h in db.query(DeliveryHistory).all():
    print(h.id, h.donor_id, h.food_type, h.quantity, h.location)
