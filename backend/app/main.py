import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import jwt, JWTError
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import (
    create_engine, Column, Integer, String, Boolean, DateTime, ForeignKey,
    Numeric, Text
)
from sqlalchemy.orm import declarative_base, sessionmaker, Session, relationship

load_dotenv()
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/saptagiri_agencies"
)
SECRET_KEY = os.getenv("SECRET_KEY", "development-only-change-me")
ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 60 * 12

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")

app = FastAPI(title="Saptagiri Agencies API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://192.168.31.153:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    email = Column(String(180), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="customer")
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)

class Brand(Base):
    __tablename__ = "brands"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)

class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True)
    name = Column(String(180), nullable=False)
    description = Column(Text, default="")
    image_url = Column(String(500), default="")
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)
    pack_size = Column(String(80), nullable=False, default="1 piece")
    sku = Column(String(80), unique=True, nullable=False)
    unit = Column(String(40), nullable=False, default="piece")
    purchase_price = Column(Numeric(12, 2), default=0)
    selling_price = Column(Numeric(12, 2), nullable=False, default=0)
    stock_qty = Column(Numeric(12, 3), nullable=False, default=0)
    min_stock = Column(Numeric(12, 3), default=5)
    active = Column(Boolean, default=True)
    category = relationship("Category")
    brand = relationship("Brand")

class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(String(30), default="Pending")
    total_amount = Column(Numeric(12, 2), nullable=False, default=0)
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    customer = relationship("User")

class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    product_name = Column(String(180), nullable=False)
    sku = Column(String(80), nullable=False)
    quantity = Column(Numeric(12, 3), nullable=False)
    unit_price = Column(Numeric(12, 2), nullable=False)
    line_total = Column(Numeric(12, 2), nullable=False)

class StockMovement(Base):
    __tablename__ = "stock_movements"
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    movement_type = Column(String(30), nullable=False)  # PURCHASE, SALE, ADJUSTMENT
    quantity_change = Column(Numeric(12, 3), nullable=False)
    reference = Column(String(120), default="")
    note = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    product = relationship("Product")

class CustomerCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=72)

class ProductCreate(BaseModel):
    name: str
    description: str = ""
    image_url: str = ""
    category_id: int
    brand_id: Optional[int] = None
    pack_size: str = "1 piece"
    sku: str
    unit: str = "piece"
    purchase_price: float = 0
    selling_price: float
    stock_qty: float = 0
    min_stock: float = 5
    active: bool = True

class OrderLineIn(BaseModel):
    product_id: int
    quantity: float = Field(gt=0)

class OrderCreate(BaseModel):
    items: list[OrderLineIn]
    notes: str = ""

class StockIn(BaseModel):
    product_id: int
    quantity: float = Field(gt=0)
    reference: str = ""
    note: str = "Purchase stock-in"

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    return pwd_context.verify(password, hashed)

def make_token(user: User):
    expires = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_MINUTES)
    return jwt.encode({"sub": str(user.id), "role": user.role, "exp": expires}, SECRET_KEY, algorithm=ALGORITHM)

def current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired login")
    user = db.get(User, user_id)
    if not user or not user.active:
        raise HTTPException(status_code=401, detail="Account is unavailable")
    return user

def admin_user(user: User = Depends(current_user)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

def product_out(p: Product):
    return {
        "id": p.id, "name": p.name, "description": p.description,
        "image_url": p.image_url, "category_id": p.category_id,
        "category": p.category.name if p.category else "",
        "brand_id": p.brand_id, "brand": p.brand.name if p.brand else "Local / Unbranded",
        "pack_size": p.pack_size, "sku": p.sku, "unit": p.unit,
        "purchase_price": float(p.purchase_price or 0),
        "selling_price": float(p.selling_price or 0),
        "stock_qty": float(p.stock_qty or 0), "min_stock": float(p.min_stock or 0),
        "active": p.active
    }

def seed(db: Session):
    if not db.query(User).filter_by(email="admin@saptagiri.local").first():
        db.add(User(name="Saptagiri Admin", email="admin@saptagiri.local",
                    password_hash=hash_password("admin123"), role="admin"))
    brands = ["Cadbury", "GRB", "Britannia", "Parle", "Nestle", "Amul",
              "ITC", "Haldirams", "MTR", "Coca-Cola", "PepsiCo", "Dabur"]
    categories = ["Chocolates", "Biscuits", "Dairy & Ghee", "Snacks",
                  "Beverages", "Staples", "Personal Care"]
    for name in categories:
        if not db.query(Category).filter_by(name=name).first():
            db.add(Category(name=name))
    for name in brands:
        if not db.query(Brand).filter_by(name=name).first():
            db.add(Brand(name=name))
    db.commit()

    for i in range(1, 4):
        email = f"customer{i}@saptagiri.local"
        if not db.query(User).filter_by(email=email).first():
            db.add(User(name=f"Demo Retailer {i}", email=email,
                        password_hash=hash_password("welcome1"), role="customer"))
    db.commit()

    if db.query(Product).count() == 0:
        cats = {x.name: x.id for x in db.query(Category).all()}
        brs = {x.name: x.id for x in db.query(Brand).all()}
        demo = [
            ("Dairy Milk", "Cadbury", "Chocolates", "10g", "CDM-010", 10, 6, 240, "piece"),
            ("Dairy Milk", "Cadbury", "Chocolates", "20g", "CDM-020", 20, 13, 180, "piece"),
            ("Dairy Milk Silk", "Cadbury", "Chocolates", "60g", "CDS-060", 80, 62, 60, "piece"),
            ("5 Star", "Cadbury", "Chocolates", "10g", "C5S-010", 10, 6, 200, "piece"),
            ("Perk", "Cadbury", "Chocolates", "15g", "CPK-015", 10, 6, 150, "piece"),
            ("Good Day", "Britannia", "Biscuits", "100g", "BR-GD100", 20, 14, 100, "packet"),
            ("Marie Gold", "Britannia", "Biscuits", "120g", "BR-MG120", 25, 18, 90, "packet"),
            ("Parle-G", "Parle", "Biscuits", "100g", "PL-PG100", 10, 7, 300, "packet"),
            ("Hide & Seek", "Parle", "Biscuits", "120g", "PL-HS120", 30, 22, 80, "packet"),
            ("Ghee", "GRB", "Dairy & Ghee", "500ml", "GRB-GH500", 350, 300, 45, "jar"),
            ("Ghee", "GRB", "Dairy & Ghee", "1L", "GRB-GH1L", 680, 590, 25, "jar"),
            ("Mixture", "GRB", "Snacks", "200g", "GRB-MI200", 60, 45, 70, "packet"),
            ("Nescafe Classic", "Nestle", "Beverages", "50g", "NES-NC050", 180, 145, 35, "jar"),
            ("KitKat", "Nestle", "Chocolates", "18g", "NES-KK018", 20, 14, 120, "piece"),
            ("Milk Powder", "Amul", "Dairy & Ghee", "500g", "AM-MP500", 230, 195, 40, "packet"),
            ("Sunfeast Dark Fantasy", "ITC", "Biscuits", "75g", "ITC-DF075", 35, 26, 65, "packet"),
            ("Aloo Bhujia", "Haldirams", "Snacks", "200g", "HAL-AB200", 55, 42, 55, "packet"),
            ("Ready Mix Idli", "MTR", "Staples", "500g", "MTR-ID500", 110, 85, 30, "packet"),
            ("Coca-Cola", "Coca-Cola", "Beverages", "750ml", "CC-750", 40, 29, 90, "bottle"),
            ("Lay's Classic", "PepsiCo", "Snacks", "52g", "PE-LC052", 20, 14, 130, "packet"),
            ("Real Juice", "Dabur", "Beverages", "1L", "DAB-RJ1L", 110, 88, 28, "pack"),
            ("Amul Butter", "Amul", "Dairy & Ghee", "100g", "AM-BT100", 60, 48, 75, "packet"),
            ("Bourbon", "Britannia", "Biscuits", "100g", "BR-BO100", 20, 14, 95, "packet"),
            ("Pepsi", "PepsiCo", "Beverages", "750ml", "PE-750", 40, 29, 80, "bottle"),
            ("Local Mixture", None, "Snacks", "1kg", "LOC-MIX1K", 120, 90, 35, "kg"),
            ("Local Chakkuli", None, "Snacks", "500g", "LOC-CH500", 90, 65, 22, "packet"),
            ("Local Nippattu", None, "Snacks", "250g", "LOC-NI250", 55, 40, 40, "packet"),
            ("Loose Sugar", None, "Staples", "1kg", "LOC-SUG1K", 48, 42, 200, "kg"),
            ("Loose Rice", None, "Staples", "1kg", "LOC-RIC1K", 65, 55, 350, "kg"),
            ("Local Papad", None, "Staples", "200g", "LOC-PAP200", 40, 28, 60, "packet"),
            ("Local Pickle", None, "Staples", "500g", "LOC-PIC500", 85, 62, 25, "jar"),
            ("Local Snack Box", None, "Snacks", "1 box", "LOC-SBX001", 150, 110, 18, "box"),
            ("Local Tea Powder", None, "Beverages", "250g", "LOC-TE250", 95, 72, 32, "packet"),
            ("Local Jaggery", None, "Staples", "1kg", "LOC-JAG1K", 70, 58, 45, "kg"),
            ("Local Buttermilk", None, "Dairy & Ghee", "500ml", "LOC-BM500", 20, 14, 50, "bottle"),
            ("Local Chilli Powder", None, "Staples", "200g", "LOC-CHP200", 65, 48, 38, "packet"),
        ]
        for name, brand, cat, pack, sku, sell, buy, qty, unit in demo:
            db.add(Product(name=name, brand_id=brs.get(brand) if brand else None,
                category_id=cats[cat], pack_size=pack, sku=sku, unit=unit,
                selling_price=sell, purchase_price=buy, stock_qty=qty,
                min_stock=10, description="Demo catalogue item"))
        db.commit()

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()

@app.get("/")
def root():
    return {"message": "Saptagiri Agencies API is running"}

@app.post("/api/auth/token")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=form.username.lower()).first()
    if not user or not verify_password(form.password, user.password_hash) or not user.active:
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    return {"access_token": make_token(user), "token_type": "bearer",
            "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role}}

@app.get("/api/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}

@app.get("/api/categories")
def categories(db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name} for c in db.query(Category).order_by(Category.name).all()]

@app.get("/api/brands")
def brands(db: Session = Depends(get_db)):
    return [{"id": b.id, "name": b.name} for b in db.query(Brand).order_by(Brand.name).all()]

@app.get("/api/products")
def products(category_id: Optional[int] = None, brand_id: Optional[int] = None,
             search: Optional[str] = None, include_inactive: bool = False,
             db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = db.query(Product)
    if user.role != "admin" or not include_inactive:
        q = q.filter(Product.active == True)
    if category_id:
        q = q.filter(Product.category_id == category_id)
    if brand_id:
        q = q.filter(Product.brand_id == brand_id)
    if search:
        q = q.filter(Product.name.ilike(f"%{search}%"))
    return [product_out(p) for p in q.order_by(Product.name).all()]

@app.post("/api/admin/products")
def create_product(data: ProductCreate, db: Session = Depends(get_db),
                   admin: User = Depends(admin_user)):
    if db.query(Product).filter_by(sku=data.sku).first():
        raise HTTPException(409, "SKU already exists")
    p = Product(**data.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    if p.stock_qty:
        db.add(StockMovement(product_id=p.id, movement_type="OPENING",
                             quantity_change=p.stock_qty, reference=p.sku,
                             note="Opening stock"))
        db.commit()
    return product_out(p)

@app.patch("/api/admin/products/{product_id}/deactivate")
def deactivate_product(product_id: int, db: Session = Depends(get_db),
                        admin: User = Depends(admin_user)):
    p = db.get(Product, product_id)
    if not p:
        raise HTTPException(404, "Product not found")
    p.active = False
    db.commit()
    return {"message": "Product deactivated"}

@app.get("/api/admin/customers")
def list_customers(db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    users = db.query(User).filter_by(role="customer").order_by(User.name).all()
    return [{"id": u.id, "name": u.name, "email": u.email, "active": u.active} for u in users]

@app.post("/api/admin/customers")
def create_customer(data: CustomerCreate, db: Session = Depends(get_db),
                    admin: User = Depends(admin_user)):
    if db.query(User).filter_by(email=data.email.lower()).first():
        raise HTTPException(409, "Email already exists")
    u = User(name=data.name, email=data.email.lower(),
             password_hash=hash_password(data.password), role="customer")
    db.add(u)
    db.commit()
    db.refresh(u)
    return {"id": u.id, "name": u.name, "email": u.email, "active": u.active}

@app.patch("/api/admin/customers/{customer_id}/deactivate")
def deactivate_customer(customer_id: int, db: Session = Depends(get_db),
                        admin: User = Depends(admin_user)):
    u = db.get(User, customer_id)
    if not u or u.role != "customer":
        raise HTTPException(404, "Customer not found")
    u.active = False
    db.commit()
    return {"message": "Customer deactivated"}

@app.post("/api/orders")
def create_order(data: OrderCreate, db: Session = Depends(get_db),
                 user: User = Depends(current_user)):
    if not data.items:
        raise HTTPException(400, "Add at least one product")
    order = Order(customer_id=user.id, notes=data.notes)
    db.add(order)
    db.flush()
    total = 0
    for line in data.items:
        p = db.get(Product, line.product_id)
        if not p or not p.active:
            raise HTTPException(400, f"Product {line.product_id} is unavailable")
        if float(p.stock_qty) < line.quantity:
            raise HTTPException(400, f"Insufficient stock for {p.name} ({p.pack_size})")
        price = float(p.selling_price)  # price always comes from server, never browser
        line_total = price * line.quantity
        total += line_total
        db.add(OrderItem(order_id=order.id, product_id=p.id, product_name=p.name,
                         sku=p.sku, quantity=line.quantity, unit_price=price,
                         line_total=line_total))
    order.total_amount = total
    db.commit()
    return {"id": order.id, "status": order.status, "total_amount": total}

@app.get("/api/orders")
def my_orders(db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = db.query(Order).order_by(Order.created_at.desc())
    if user.role != "admin":
        q = q.filter(Order.customer_id == user.id)
    result = []
    for o in q.all():
        items = db.query(OrderItem).filter_by(order_id=o.id).all()
        result.append({
            "id": o.id, "customer_id": o.customer_id,
            "customer_name": o.customer.name, "status": o.status,
            "total_amount": float(o.total_amount), "created_at": o.created_at.isoformat(),
            "items": [{"product_name": i.product_name, "sku": i.sku,
                       "quantity": float(i.quantity), "unit_price": float(i.unit_price),
                       "line_total": float(i.line_total)} for i in items]
        })
    return result

@app.patch("/api/admin/orders/{order_id}/dispatch")
def dispatch_order(order_id: int, db: Session = Depends(get_db),
                   admin: User = Depends(admin_user)):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    if order.status != "Pending":
        raise HTTPException(400, "Only pending orders can be dispatched")
    items = db.query(OrderItem).filter_by(order_id=order.id).all()
    # Validate all stock first, then deduct atomically in this transaction.
    for item in items:
        p = db.get(Product, item.product_id)
        if not p or float(p.stock_qty) < float(item.quantity):
            raise HTTPException(409, f"Insufficient stock for {item.product_name}")
    for item in items:
        p = db.get(Product, item.product_id)
        p.stock_qty = float(p.stock_qty) - float(item.quantity)
        db.add(StockMovement(product_id=p.id, movement_type="SALE",
            quantity_change=-float(item.quantity), reference=f"ORDER-{order.id}",
            note=f"Dispatched to {order.customer.name}"))
    order.status = "Dispatched"
    db.commit()
    return {"message": "Order dispatched and stock deducted"}

@app.post("/api/admin/stock-in")
def stock_in(data: StockIn, db: Session = Depends(get_db),
             admin: User = Depends(admin_user)):
    p = db.get(Product, data.product_id)
    if not p:
        raise HTTPException(404, "Product not found")
    p.stock_qty = float(p.stock_qty) + data.quantity
    db.add(StockMovement(product_id=p.id, movement_type="PURCHASE",
        quantity_change=data.quantity, reference=data.reference, note=data.note))
    db.commit()
    return {"message": "Stock updated", "stock_qty": float(p.stock_qty)}

@app.get("/api/admin/stock-ledger")
def stock_ledger(db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    rows = db.query(StockMovement).order_by(StockMovement.created_at.desc()).limit(300).all()
    return [{"id": r.id, "product": r.product.name, "sku": r.product.sku,
             "type": r.movement_type, "quantity_change": float(r.quantity_change),
             "reference": r.reference, "note": r.note, "created_at": r.created_at.isoformat()}
            for r in rows]

@app.get("/api/admin/dashboard")
def dashboard(db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    return {
        "products": db.query(Product).filter_by(active=True).count(),
        "customers": db.query(User).filter_by(role="customer", active=True).count(),
        "pending_orders": db.query(Order).filter_by(status="Pending").count(),
        "low_stock": db.query(Product).filter(Product.active == True,
            Product.stock_qty <= Product.min_stock).count(),
        "orders": db.query(Order).count()
    }
