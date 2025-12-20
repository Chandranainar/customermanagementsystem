import random
from datetime import datetime, timedelta
from faker import Faker
from sqlalchemy.orm import Session

# --- Project Imports ---
from database import SessionLocal, Base, engine
from models import Customer 

# --- Setup ---
NUM_CUSTOMERS = 150  
FAKE = Faker(['en_IN', 'en_US']) 

GENDERS = ["Male", "Female", "Other"]
CITIES = ["Chennai", "Coimbatore", "Bangalore", "Mumbai", "Delhi", "New York", "London"]
STATES = ["Tamil Nadu", "Karnataka", "Maharashtra", "Delhi", "New York"]
COUNTRIES = ["India", "USA", "UK"]

def get_random_date(start_year=1980, end_year=2012):
    """Generates a random date of birth string."""
    start_date = datetime(start_year, 1, 1)
    end_date = datetime(end_year, 12, 31)
    days_between = (end_date - start_date).days
    random_date = start_date + timedelta(days=random.randrange(days_between))
    return random_date.strftime("%Y-%m-%d")

def seed_database(db: Session):
    print("--- Starting Database Seeding (Strict No-Null Mode) ---")
    
    for i in range(NUM_CUSTOMERS):
        try:
            # 1. Generate unique data to satisfy constraints
            name = FAKE.name()
            email = FAKE.unique.email()
            # Ensure phone is exactly 10 digits as per your validation rules
            phone = ''.join(random.choices('6789', k=1)) + ''.join(random.choices('0123456789', k=9))
            
            # 2. Prevent Nulls by ensuring fallback values
            city = random.choice(CITIES)
            state = random.choice(STATES)
            country = random.choice(COUNTRIES)
            pincode = str(random.randint(110000, 999999)) # Generates valid 6-digit pincode
            area = FAKE.street_name() # Simpler than full address to avoid comma issues

            # 3. Create object with ALL fields populated
            customer = Customer(
                name=name,
                email=email,
                phone=phone,
                dob=get_random_date(),
                gender=random.choice(GENDERS), # Now mandatory in your logic
                city=city,
                state=state,
                country=country,
                area=area,
                pincode=pincode,
                profile_image="default.png",
                is_deleted=False # Explicitly set for the new column
            )
            
            db.add(customer)
            
            if (i + 1) % 25 == 0:
                db.commit() # Periodic commits for efficiency
                print(f"Committed {i + 1} records...")

        except Exception as e:
            print(f"Skipping record {i} due to error: {e}")
            db.rollback()
            
    db.commit()
    print(f"--- Successfully seeded {NUM_CUSTOMERS} customers ---")

if __name__ == '__main__':
    db = SessionLocal()
    try:
        # metadata.create_all is safe to run; it won't delete existing data
        Base.metadata.create_all(bind=engine)
        seed_database(db)
    finally:
        db.close()