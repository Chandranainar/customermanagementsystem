from database import SessionLocal
from models import User
from auth_utils import hash_password # Assumes you have the utility we discussed

def create_initial_admin():
    db = SessionLocal()
    # Check if admin already exists
    existing_user = db.query(User).filter(User.username == "admin@cms.com").first()
    
    if not existing_user:
        new_user = User(
            username="admin@cms.com",
            password_hash=hash_password("admin123"), # This will be securely hashed
            role="admin"
        )
        db.add(new_user)
        db.commit()
        print("Admin user created successfully!")
    else:
        print("Admin already exists.")
    db.close()

if __name__ == "__main__":
    create_initial_admin()