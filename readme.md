

1. Overview 

This project is a small Coupon Management System where we can:

Create new coupons

Store them in-memory (no DB for now, simple approach)

Given a user + cart, figure out which coupon is the best

Follow rules from the assignment like eligibility, date validity, usage limit, etc.

Basically, the API acts like a “smart coupon engine”.

2. Core Features (As PDF demanded)
1️ Create Coupon API

Accept coupon data via JSON

Validate discountType, dates, eligibility fields, etc

Reject duplicate coupon codes

Store coupon in in-memory store (COUPONS dict)

2️ Get Best Coupon API

Input: { "user": {...}, "cart": {...} }

Evaluate all coupons to check:

Date validity

Usage limit per user

Eligibility rules

Discount calculations

Pick coupon using priority:

Highest discount

Earliest expiry

Lexicographically lowest code

3️ Eligibility Rules Implemented

User Tier (NEW, GOLD, etc)

Minimum lifetime spend

Minimum orders placed

First-order-only

Allowed countries

Cart minimum value

Required categories / excluded categories

Minimum item count

4️ Seed Data (As required in PDF)

Seeded user:

email: hire-me@anshumat.org

password: HireMe@2025!

userTier = NEW

Few demo coupons automatically loaded at startup:

WELCOME100

FEST10

3. Tech Stack

FastAPI (main backend framework)

Pydantic (validation & models)

Uvicorn (server runner)

In-memory store (no DB to keep project simple)

4. Data Models (as per PDF spec)
Coupon
code: str
description: str
discountType: "FLAT" | "PERCENT"
discountValue: number
maxDiscountAmount?: number
startDate: date
endDate: date
usageLimitPerUser?: number
eligibility?: Eligibility

Eligibility
allowedUserTiers?: [string]
minLifetimeSpend?: number
minOrdersPlaced?: number
firstOrderOnly?: boolean
allowedCountries?: [string]

minCartValue?: number
applicableCategories?: [string]
excludedCategories?: [string]
minItemsCount?: number

User
userId: string
userTier?: string
country?: string
lifetimeSpend?: number
ordersPlaced?: number

Cart
items: [
  {
    productId: string
    category: string
    unitPrice: number
    quantity: number
  }
]

5. Best Coupon Selection Logic

(Explained in simple human words)

Filter out coupons that are expired

Filter out coupons that exceed usage limit per user

Validate user + cart eligibility fields

Calculate discount amount:

FLAT → just the value

PERCENT → (value / 100) * cart_value, capped by maxDiscountAmount

Choose the winner based on:

Bigger discount wins

If same → coupon expiring sooner wins

If still same → lexicographically smaller code wins

6. API Endpoints
➤ POST /coupons

Create a new coupon.

Example:
curl -X POST http://localhost:8000/coupons \
 -H "Content-Type: application/json" \
 -d '{
   "code":"BIG50",
   "description":"50 off sample",
   "discountType":"FLAT",
   "discountValue":50,
   "startDate":"2023-01-01",
   "endDate":"2099-12-31",
   "usageLimitPerUser":1,
   "eligibility":{"minCartValue":500}
 }'

➤ GET /coupons

List all stored coupons.

➤ POST /best-coupon

Returns best coupon based on user + cart.

Example:
curl -X POST http://localhost:8000/best-coupon \
 -H "Content-Type: application/json" \
 -d '{
   "user":{
      "userId":"u123",
      "userTier":"NEW",
      "country":"IN",
      "lifetimeSpend":1200,
      "ordersPlaced":0
   },
   "cart":{
      "items":[
        {"productId":"p1","category":"electronics","unitPrice":800,"quantity":1},
        {"productId":"p2","category":"fashion","unitPrice":400,"quantity":1}
      ]
   }
 }'

7. How to Run the Project (super easy)
1️ Install deps
python -m venv venv
source venv/bin/activate     # windows: venv\Scripts\activate
pip install -r requirements.txt

2️  Start server
uvicorn main:app --reload --port 8000

3️ Open Swagger UI
http://localhost:8000/docs

8. Assumptions (matching PDF)

Duplicate coupon codes → rejected

If eligibility object missing → treat as open coupon

If a stored coupon has bad eligibility payload → skip that coupon

In-memory only — restart resets coupons

Best coupon doesn’t auto-increment usage (PDF didn't demand)

Date comparison uses UTC date

9. Known Limitations (intentional simple build)

No authentication or login logic

No database

Usage record update not automatically triggered

Discount calculations assume correct currency formatting

