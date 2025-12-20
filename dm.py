from database import SessionLocal
from models import User

def patch_staff_to_user_role():
    db = SessionLocal()
    try:
        # Find all users currently marked as 'staff'
        staff_users = db.query(User).filter(User.role == "staff").all()
        
        count = 0
        for user in staff_users:
            user.role = "user" # Change the value
            count += 1
        
        db.commit() # Save changes to the database
        print(f"Success: {count} users updated from 'staff' to 'user'.")
    except Exception as e:
        db.rollback()
        print(f"Error during update: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    patch_staff_to_user_role()