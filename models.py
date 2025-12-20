from sqlalchemy import Column, Integer, String, DateTime, func, UniqueConstraint, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from database import Base 

# ==============================================================================
# 1. USER MODEL (Security & Authentication)
# ==============================================================================
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False) # Login Email
    password_hash = Column(String, nullable=False)                    # Bcrypt Hash
    role = Column(String, default="user")                            # 'admin' or 'staff'
    
    # FOREIGN KEY: The bridge to the Customer table
    # Set nullable=True so a "Super Admin" doesn't have to be a customer
    customer_id = Column(Integer, ForeignKey("customers.customer_id"), nullable=True)

    # RELATIONSHIP: Join the tables in Python
    # This allows: user.profile.name
    profile = relationship("Customer", back_populates="user_account", uselist=False)

# ==============================================================================
# 2. CUSTOMER MODEL (Master Data)
# ==============================================================================
class Customer(Base):
    __tablename__ = "customers"
    
    customer_id = Column(Integer, primary_key=True, index=True)

    # Unique Fields
    email = Column(String, unique=True, index=True, nullable=False)
    phone = Column(String(10), unique=True, nullable=False) 

    # Image & Soft Delete
    profile_image = Column(String, default="default.png") 
    date_created = Column(DateTime(timezone=True), server_default=func.now(),nullable=False)
    is_deleted = Column(Boolean, default=False, server_default="0")

    # Demographic Fields
    name = Column(String, nullable=False)
    dob = Column(String, nullable=False) 
    gender = Column(String,nullable=False)
    city = Column(String)
    state = Column(String)
    country = Column(String)
    area = Column(String)
    pincode = Column(String(6)) 

    # RELATIONSHIP: Link back to the user account
    user_account = relationship("User", back_populates="profile", uselist=False)

    __table_args__ = (
        UniqueConstraint('email'),
        UniqueConstraint('phone'),
    )

    def __repr__(self):
        return f"<Customer(id={self.customer_id}, name='{self.name}', email='{self.email}')>"