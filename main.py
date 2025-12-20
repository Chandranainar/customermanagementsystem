import os
import shutil
import uuid
from typing import Optional, List
from datetime import datetime
# Look at your existing imports and add User here
from models import Customer, User
from fastapi import FastAPI, Depends, Request, Form, HTTPException, File, UploadFile, Query
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import or_, func # Import 'func' and 'or_' for searching
from auth_utils import verify_password # Import your new utility
from fpdf import FPDF # New library for PDF generation
from starlette.middleware.sessions import SessionMiddleware
# --- CORRECTED IMPORTS: Using absolute imports (Fixes startup error) ---
from database import engine, Base, get_db
from models import Customer
from auth_utils import hash_password # Ensure this is imported at the top
# --------------------------------------------------------
from fastapi import FastAPI, Depends, Request, Form, HTTPException, File, UploadFile, Query, status
# --- Initialization and Setup ---
from starlette.middleware.base import BaseHTTPMiddleware
# Create the database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="FastAPI Customer CMS")


# Add this after creating your app = FastAPI()
# 1. First, define the class
class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        public_paths = ["/login", "/static", "/favicon.ico"]
        path = request.url.path

        # 1. Allow public paths to pass through
        if any(path.startswith(p) for p in public_paths):
            return await call_next(request)

        # 2. Check if user is logged in
        user_id = request.session.get("user_id")
        if not user_id:
            return RedirectResponse(url="/login", status_code=302)

        # 3. CRITICAL FIX: Verify the user's current role in the DB
        # This handles users who were deactivated while already logged in
        db = next(get_db())
        try:
            user = db.query(User).filter(User.id == user_id).first()

            if not user or user.role == "deactivate":
                request.session.clear() # Wipe the session to prevent auto-login
                
                # We redirect with a 'msg' parameter for the user to see
                return RedirectResponse(
                    url="/login?msg=Your account has been deactivated. Please contact Admin.", 
                    status_code=302
                )
        finally:
            db.close() # Ensure DB connection is closed

        return await call_next(request)

# 2. Then, add the middlewares to the app
# Note: SessionMiddleware must be FIRST for the session to be available

app.add_middleware(AuthMiddleware)
app.add_middleware(SessionMiddleware, secret_key="your-secret-key") 
templates = Jinja2Templates(directory="templates")

STATIC_DIR = "static"
IMAGE_DIR = os.path.join(STATIC_DIR, "images")

os.makedirs(IMAGE_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# --- File Handling Utilities ---
def get_current_user(request: Request, db: Session = Depends(get_db)):
    # This logic depends on how you store sessions (Cookies or JWT)
    user_id = request.session.get("user_id") 
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return db.query(User).filter(User.id == user_id).first()

def admin_required(current_user: User = Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Only Admins can perform this action"
        )
    return current_user

def save_uploaded_image(file: UploadFile) -> str:
    """Saves the uploaded image and returns its unique filename."""
    extension = file.filename.split(".")[-1] if "." in file.filename else "jpg"
    unique_filename = f"{uuid.uuid4()}.{extension}"
    file_path = os.path.join(IMAGE_DIR, unique_filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return unique_filename

def delete_image_file(filename: str):
    """Deletes the image file from the static/images directory."""
    if filename and filename != "default.png":
        file_path = os.path.join(IMAGE_DIR, filename)
        if os.path.exists(file_path):
            os.remove(file_path)

# --- Validation Utility ---

def validate_fields(phone: str, email: str, db: Session, current_id: Optional[int] = None):
    """Performs strict validation for phone, pincode length, and uniqueness checks."""
    
    if not (phone and len(phone) == 10 and phone.isdigit()):
        raise HTTPException(status_code=400, detail="Phone must be exactly 10 digits.")
    
  

    # Uniqueness Validation (handles update logic correctly)
    email_check = db.query(Customer).filter(Customer.email == email)
    if current_id:
        email_check = email_check.filter(Customer.customer_id != current_id)
    if email_check.first():
        raise HTTPException(status_code=400, detail="Email already exists.")

    phone_check = db.query(Customer).filter(Customer.phone == phone)
    if current_id:
        phone_check = phone_check.filter(Customer.customer_id != current_id)
    if phone_check.first():
        raise HTTPException(status_code=400, detail="Phone number already exists.")

# --- PDF Generation Utility ---

class CustomerPDF(FPDF):
    """Custom FPDF class for generating the customer detail report."""
    def header(self):
        self.set_font('Arial', 'B', 15)
        self.cell(0, 10, 'Customer Data Export', 0, 1, 'C')

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

    def chapter_title(self, title):
        self.set_font('Arial', 'B', 12)
        self.cell(0, 6, title, 0, 1, 'L')
        self.ln(4)

    def chapter_body(self, data):
        self.set_font('Arial', '', 10)
        for key, value in data.items():
            self.set_font('Arial', 'B', 10)
            self.cell(40, 7, f"{key}:", 0, 0)
            self.set_font('Arial', '', 10)
            self.cell(0, 7, str(value), 0, 1)
        self.ln(2)

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, msg: Optional[str] = None):
    """
    Displays the login form and catches 'msg' from the URL 
    to show deactivation or logout alerts.
    """
    return templates.TemplateResponse("login.html", {
        "request": request, 
        "msg": msg  # This passes the 'msg' variable to your HTML template
    })
@app.post("/login")
async def login_action(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.username == username).first()
    
    if not user or not verify_password(password, user.password_hash): 
        return templates.TemplateResponse("login.html", {
            "request": request, 
            "error": "Invalid email or password."
        })

    # --- CRITICAL: Save identity to session to stop the 401 error ---
    request.session["user_id"] = user.id
    request.session["user_role"] = user.role
    # ---------------------------------------------------------------

    return RedirectResponse(url="/customers?msg=Welcome back!", status_code=302)




# ==============================================================================
# 1. CORE ROUTES: Dashboard (Read/Filter/Search/Paginate)
# ==============================================================================

@app.get("/", response_class=RedirectResponse, include_in_schema=False)
async def root(request: Request):
    """Checks if user is logged in before allowing entry."""
    if "user_id" in request.session:
        return RedirectResponse(url="/customers", status_code=302)
    return RedirectResponse(url="/login", status_code=302)

@app.get("/customers", response_class=HTMLResponse)
def customer_dashboard(
    request: Request, 
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search_term: Optional[str] = Query(None),
    city: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    pincode: Optional[str] = Query(None),
    gender: Optional[str] = Query(None),
    msg: Optional[str] = Query(None), 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user) 
):
    """Serves the dashboard with list, supporting pagination, search, and filtering."""
    
    # Start with base query of non-deleted customers
    query = db.query(Customer).filter(Customer.is_deleted == False)
    
    # --- NEW PRIORITY SORTING LOGIC ---
    # This ensures the current logged-in user's record is ALWAYS at the very top (Page 1)
    # We sort by the boolean condition (customer_id == current_user.customer_id) in descending order
    query = query.order_by(
        (Customer.customer_id == current_user.customer_id).desc(),
        Customer.customer_id.asc()  # Secondary sort for the rest of the list
    )
    # ----------------------------------
    
    # 1. Unified Search Implementation (Text + ID)
    if search_term:
        search = f"%{search_term}%"
        search_filters = [
            Customer.name.ilike(search),
            Customer.email.ilike(search),
            Customer.phone.ilike(search),
            Customer.city.ilike(search)
        ]
        if search_term.isdigit():
            search_filters.append(Customer.customer_id == int(search_term))
        query = query.filter(or_(*search_filters))
        
    # 2. Filtering Implementation
    if city: query = query.filter(Customer.city.ilike(f"%{city}%"))
    if state: query = query.filter(Customer.state.ilike(f"%{state}%"))
    if pincode: query = query.filter(Customer.pincode == pincode)
    if gender: query = query.filter(Customer.gender == gender)

    total_items = query.count()
    total_pages = (total_items + page_size - 1) // page_size
    
    # 3. Pagination Implementation
    skip = (page - 1) * page_size
    customers = query.offset(skip).limit(page_size).all()
    
    context = {
        "request": request, 
        "customers": customers,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "total_items": total_items,
        "search_term": search_term or "",
        "city": city or "",
        "state": state or "",
        "pincode": pincode or "",
        "gender": gender or "",
        "msg": msg,
        "user_role": current_user.role, 
        "user": current_user,
        "current_user_cid": current_user.customer_id # Crucial for highlighting the row in HTML
    }
    return templates.TemplateResponse("customer_management.html", context)
# ==============================================================================
# 2. CREATE (Required for adding new data)
# ==============================================================================

@app.get("/customers/create", response_class=HTMLResponse)
def create_customer_form(request: Request):
    """Serves the form to create a new customer."""
    return templates.TemplateResponse("create_customer.html", {"request": request})



@app.post("/customers/create")
async def create_customer(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(""),
    pincode: str = Form(""),
    dob: str = Form(""),      
    gender: str = Form(...),
    city: str = Form(None),
    state: str = Form(None),
    country: str = Form(None),
    area: str = Form(None),
    profile_image: UploadFile = File(None),
    db: Session = Depends(get_db),
    admin: User = Depends(admin_required) # Only Admins can add new users
):
    try:
        if not dob:
            raise HTTPException(status_code=400, detail="Date of Birth is required.")
        validate_fields(phone, email, db)

    except HTTPException as e:
        return templates.TemplateResponse("create_customer.html", {
            "request": request, "error": e.detail,
            "name": name, "email": email, "phone": phone, "pincode": pincode,
            "dob": dob, "gender": gender, "city": city, "state": state, 
            "country": country, "area": area
        })

    image_filename = "default.png"
    if profile_image and profile_image.filename:
        image_filename = save_uploaded_image(profile_image)

    # 1. Create the Customer record
    new_customer = Customer(
        name=name, email=email, phone=phone, pincode=pincode,
        dob=dob, gender=gender, city=city, state=state,
        country=country, area=area, profile_image=image_filename
    )
    db.add(new_customer)
    
    # 2. Flush to get the customer_id from the database
    db.flush() 

    # 3. Automatically create the User account for this customer
    # Username defaults to email, password defaults to 'Welcome123'
    new_user = User(
        username=email, 
        password_hash=hash_password("Welcome123"), # Secure the default password
        role="user",
        customer_id=new_customer.customer_id # Link them together
    )
    db.add(new_user)
    #todo: send password details through email
    # 4. Commit both records as one transaction
    db.commit()
    
    return RedirectResponse(url="/customers?msg=Customer and Login Account created!", status_code=303)
# ==============================================================================
# 3. VIEW/VISUALIZE (Required for 'Visualize' button)
# ==============================================================================

@app.get("/customers/view/{customer_id}", response_class=HTMLResponse)
def customer_detail(customer_id: int, request: Request, db: Session = Depends(get_db)):
    """Serves the customer_detail.html view, displaying the full record and image."""
    customer = db.query(Customer).filter(Customer.customer_id == customer_id, Customer.is_deleted == False).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
        
    return templates.TemplateResponse("customer_detail.html", {"request": request, "customer": customer})


# ==============================================================================
# 4. EDIT/UPDATE (Required for 'Edit' button)
# ==============================================================================

@app.get("/customers/edit/{customer_id}", response_class=HTMLResponse)
def edit_customer_form(customer_id: int, request: Request, db: Session = Depends(get_db)):
    """Serves the form to edit an existing customer."""
    customer = db.query(Customer).filter(Customer.customer_id == customer_id, Customer.is_deleted == False).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
        
    return templates.TemplateResponse("edit_customer.html", {"request": request, "customer": customer})

@app.post("/customers/edit/{customer_id}")
async def update_customer(
    request: Request,
    customer_id: int,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(""),    
    pincode: str = Form(""),
    dob: str = Form(""),      
    gender: str = Form(None),
    city: str = Form(None),
    state: str = Form(None),
    country: str = Form(None),
    area: str = Form(None),
    profile_image: UploadFile = File(None), 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user) # Fetches logged-in user
):
    # --- SECURITY GUARD: RBAC + OWNERSHIP ---
    # Block if the user is NOT an admin AND NOT the owner of the record
    if current_user.role != "admin" and current_user.customer_id != customer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="You are not authorized to edit this record."
        )
    # ----------------------------------------

    customer = db.query(Customer).filter(Customer.customer_id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    try:
        if not dob:
            raise HTTPException(status_code=400, detail="Date of Birth is required.")
        validate_fields(phone, email, db, current_id=customer_id)

    except HTTPException as e:
        return templates.TemplateResponse("edit_customer.html", {
            "request": request,
            "error": e.detail,
            "customer": {
                "customer_id": customer_id, "name": name, "email": email,
                "phone": phone, "dob": dob, "gender": gender,
                "city": city, "state": state, "country": country,
                "area": area, "pincode": pincode,
                "profile_image": customer.profile_image 
            }
        })

    # --- IMAGE UPDATE LOGIC ---
    if profile_image and profile_image.filename:
        if customer.profile_image and customer.profile_image != "default.png":
            delete_image_file(customer.profile_image)
        customer.profile_image = save_uploaded_image(profile_image)

    # Update text fields
    customer.name, customer.email = name, email
    customer.phone, customer.pincode = phone, pincode
    customer.dob, customer.gender = dob, gender
    customer.city, customer.state = city, state
    customer.country, customer.area = country, area
    
    db.commit()
    success_msg = f"Customer {name} edited successfully"
    return RedirectResponse(url=f"/customers?msg={success_msg}", status_code=303)
# ==============================================================================
# 5. DELETE (Required for 'Delete' button)
# ==============================================================================

@app.delete("/customers/delete/{customer_id}", response_class=RedirectResponse)
def delete_customer(
    customer_id: int, 
    db: Session = Depends(get_db), 
    admin: User = Depends(admin_required)
):
    """Soft deletes customer and deactivates their associated user login."""
    # 1. Look for the customer profile
    customer = db.query(Customer).filter(
        Customer.customer_id == customer_id, 
        Customer.is_deleted == False
    ).first()
    
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found or already deleted")

    # 2. SOFT DELETE: Mark the profile as deleted
    customer.is_deleted = True 

    # 3. DEACTIVATE USER: Find the login account and change the role
    user_account = db.query(User).filter(User.customer_id == customer_id).first()
    if user_account:
        user_account.role = "deactivate" # This flag will be used to block login
    
    # 4. Commit all changes at once
    db.commit()
    
    return RedirectResponse(url="/customers?msg=Account Deactivated Successfully", status_code=303)



# --- Locate this function in your main.py file and replace it ---
@app.get("/logout")
async def logout(request: Request):
    # Clear all data from the session
    request.session.clear() 
    # Redirect to login with a logout confirmation
    return RedirectResponse(url="/login?msg=You have been logged out", status_code=302)


@app.get("/customers/pdf/{customer_id}")
def export_customer_data_pdf(customer_id: int, db: Session = Depends(get_db)):
    """Exports the customer's full data record as a PDF file, including the image."""
    customer = db.query(Customer).filter(Customer.customer_id == customer_id, Customer.is_deleted == False).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    pdf = CustomerPDF()
    pdf.add_page()
    
    # Define PDF Content Data
    customer_data = {
        "Name": customer.name, "Email": customer.email, "Phone": customer.phone,
        "Gender": customer.gender, "Date of Birth": customer.dob, "Area": customer.area,
        "City": customer.city, "State": customer.state, "Country": customer.country, 
        "Pincode": customer.pincode, "Date Created": customer.date_created.strftime('%Y-%m-%d %H:%M:%S'),
    }
    
    pdf.chapter_title(f"Customer ID: {customer.customer_id} - {customer.name}")

    # --- NEW IMAGE INSERTION LOGIC ---
    IMAGE_DIR = os.path.join("static", "images")
    image_filename = customer.profile_image
    image_path = os.path.join(IMAGE_DIR, image_filename)
    
    # Check if a non-default image file exists
    if image_filename and image_filename != "default.png" and os.path.exists(image_path):
        try:
            # Insert image at X=150mm from left, Y=30mm from top, with a width of 40mm
            pdf.image(image_path, x=150, y=30, w=40)
            pdf.ln(20) # Add a vertical space below where the image is placed
        except Exception as e:
            # Handle cases where image format might be unsupported by fpdf2
            pdf.set_text_color(255, 0, 0)
            pdf.cell(0, 10, f"Error loading image: {e}", 0, 1, 'L')
            pdf.set_text_color(0, 0, 0)

    # Output the textual data
    pdf.chapter_body(customer_data)
    
    pdf_bytes = bytes(pdf.output(dest='S'))
    
    return Response(
        content=pdf_bytes,
        media_type='application/pdf',
        headers={
            'Content-Disposition': f'attachment; filename=customer_{customer_id}_data.pdf'
        }
    )