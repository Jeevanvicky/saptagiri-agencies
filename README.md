# Saptagiri Agencies – B2B Ordering Portal

A starter full-stack project with:
- React + Vite + plain CSS frontend
- FastAPI backend
- PostgreSQL database + SQLAlchemy
- Admin-created customer accounts
- Brand/category browsing (brand is optional)
- Product variants / pack sizes with independent SKU, price and stock
- Customer ordering (customers cannot edit prices or products)
- Admin product/customer/order management
- Stock ledger and purchase stock-in endpoint
- Demo seed catalogue (12 brands, 24 branded variants/products and 12 local products)

## 1. Requirements
- Python 3.10+
- Node.js 20+
- PostgreSQL 14+

## 2. Configure backend

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

Create a PostgreSQL database named `saptagiri_agencies`, then copy `.env.example` to `.env` and update `DATABASE_URL`.

Run the API:

```bash
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

The tables and demo data are created automatically on first run.

## 3. Configure frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

## Demo accounts
- Admin: `admin@saptagiri.local`
- Password: `admin123`

The seed script creates three demo customer accounts:
- `customer1@saptagiri.local`
- `customer2@saptagiri.local`
- `customer3@saptagiri.local`

Their initial password is `welcome1`.

Admin can create more customers from the Customers tab.

## Stock rules in this starter
- Customer submits an order → order is created as `Pending`; stock is not deducted yet.
- Admin marks the order `Dispatched` → stock is deducted and a stock-ledger movement is recorded.
- Admin records purchase stock-in → stock increases and a ledger movement is recorded.
- Do not delete products that have transaction history in a real deployment; deactivate them instead.

## Important before production
This is a runnable starter, not a production-ready accounting or ERP system. Before going live:
1. Change demo credentials and use strong unique passwords.
2. Use HTTPS, secure secret management, backups and database migrations.
3. Add proper audit logs, invoice numbering, GST/tax rules and payment reconciliation.
4. Add server-side validation for business-specific units, carton conversions and customer pricing.
5. Review role permissions and test concurrent stock dispatches.
6. Do not expose public customer registration; admin creates accounts.

Passwords are hashed using bcrypt. The backend currently accepts passwords with a minimum of 6 characters to match the requested simple login rule, but stronger passwords are strongly recommended.
