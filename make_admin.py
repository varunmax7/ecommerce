from app import app, db, User

email = "karthik123@gmail.com"

with app.app_context():  # ✅ Create an application context
    user = User.query.filter_by(email=email).first()

    if user:
        user.is_admin = True
        db.session.commit()
        print(f"✅ {user.username} is now an admin!")
    else:
        print("⚠️ User not found. Make sure the email is correct.")