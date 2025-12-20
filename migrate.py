from database import SessionLocal
from models import Customer, User
from auth_utils import hash_password

def migrate_customers_to_users():
    db = SessionLocal()
    customers = db.query(Customer).all()
    
    for cust in customers:
        # Check if user already exists for this customer
        existing = db.query(User).filter(User.username == cust.email).first()
        
        if not existing:
            # Create a user account using their email as username
            new_user = User(
                username=cust.email,
                # Default password is 'Welcome@123' (Securely Hashed)
                password_hash=hash_password("Welcome@123"), 
                role="staff",
                customer_id=cust.customer_id
            )
            db.add(new_user)
            print(f"Created user for: {cust.name}")
    
    db.commit()
    db.close()
    print("Migration complete!")

if __name__ == "__main__":
    migrate_customers_to_users()