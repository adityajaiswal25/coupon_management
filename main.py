

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, validator, ValidationError
from typing import List, Optional, Dict, Any
from datetime import date, datetime
import os

app = FastAPI()


COUPONS: Dict[str, Dict[str, Any]] = {}
USAGE_RECORD: Dict[str, Dict[str, int]] = {}


SEED_USER = {
    "email": "hire-me@anshumat.org",
    "password": "HireMe@2025!",
    "userId": "u_hireme",
    "userTier": "NEW",
    "country": "IN",
    "lifetimeSpend": 0,
    "ordersPlaced": 0
}


class Eligibility(BaseModel):
    allowedUserTiers: Optional[List[str]] = None
    minLifetimeSpend: Optional[float] = None
    minOrdersPlaced: Optional[int] = None
    firstOrderOnly: Optional[bool] = None
    allowedCountries: Optional[List[str]] = None

    minCartValue: Optional[float] = None
    applicableCategories: Optional[List[str]] = None
    excludedCategories: Optional[List[str]] = None
    minItemsCount: Optional[int] = None

class CouponIn(BaseModel):
    code: str
    description: Optional[str] = ""
    discountType: str  # "FLAT" or "PERCENT"
    discountValue: float
    maxDiscountAmount: Optional[float] = None
    startDate: date
    endDate: date
    usageLimitPerUser: Optional[int] = None
    eligibility: Optional[Eligibility] = None

    @validator("discountType")
    def dtype_valid(cls, v):
        if v not in ("FLAT", "PERCENT"):
            raise ValueError("discountType must be 'FLAT' or 'PERCENT'")
        return v

    @validator("endDate")
    def dates_order(cls, v, values):
        if "startDate" in values and v < values["startDate"]:
            raise ValueError("endDate must be on/after startDate")
        return v

class UserContext(BaseModel):
    userId: str
    userTier: Optional[str] = None
    country: Optional[str] = None
    lifetimeSpend: Optional[float] = 0.0
    ordersPlaced: Optional[int] = 0

class CartItem(BaseModel):
    productId: str
    category: str
    unitPrice: float
    quantity: int

class Cart(BaseModel):
    items: List[CartItem]


def today_date() -> date:

    return datetime.utcnow().date()

def cart_value(cart: Cart) -> float:
    return sum(i.unitPrice * i.quantity for i in cart.items)

def items_count(cart: Cart) -> int:
    return sum(i.quantity for i in cart.items)

def categories_in_cart(cart: Cart) -> List[str]:
    return [i.category for i in cart.items]

def eligibility_matches(elig: Eligibility, user: UserContext, cart: Cart) -> bool:
   
    if elig.allowedUserTiers and (user.userTier not in elig.allowedUserTiers):
        return False
    if elig.minLifetimeSpend is not None and (user.lifetimeSpend or 0) < elig.minLifetimeSpend:
        return False
    if elig.minOrdersPlaced is not None and (user.ordersPlaced or 0) < elig.minOrdersPlaced:
        return False
    if elig.firstOrderOnly and (user.ordersPlaced and user.ordersPlaced > 0):
        return False
    if elig.allowedCountries and (user.country not in elig.allowedCountries):
        return False

    cv = cart_value(cart)
    if elig.minCartValue is not None and cv < elig.minCartValue:
        return False
    if elig.minItemsCount is not None and items_count(cart) < elig.minItemsCount:
        return False


    if elig.applicableCategories:
        cart_cats = categories_in_cart(cart)
        if not any(c in cart_cats for c in elig.applicableCategories):
            return False

    if elig.excludedCategories:
        cart_cats = categories_in_cart(cart)
        if any(c in cart_cats for c in elig.excludedCategories):
            return False

    return True

def compute_discount_amount(coupon: Dict[str, Any], cart: Cart) -> float:
    cv = cart_value(cart)
    if coupon["discountType"] == "FLAT":
        disc = float(coupon["discountValue"])
    else:
        disc = (float(coupon["discountValue"]) / 100.0) * cv
        if coupon.get("maxDiscountAmount") is not None:
            disc = min(disc, float(coupon["maxDiscountAmount"]))
    return min(disc, cv)


@app.post("/coupons", status_code=201)
def create_coupon(payload: CouponIn):
    """
    Create a coupon. This will **reject** duplicate codes (intentionally).
    Body example similar to assignment.
    """
    code = payload.code.strip()
    if code in COUPONS:

        raise HTTPException(status_code=409, detail=f"Coupon {code} already exists (duplicate)")

    obj = payload.dict()
    obj["createdAt"] = datetime.utcnow().isoformat()
  
    COUPONS[code] = obj
    return {"ok": True, "coupon": obj}

@app.get("/coupons")
def list_coupons():

    return {"coupons": list(COUPONS.values())}

@app.post("/best-coupon")
def best_coupon(body: Dict):
    """
    Accepts JSON:
      { "user": {...}, "cart": {...} }
    Returns best coupon or null if none.
    """
    try:
        user = UserContext(**body.get("user", {}))
        cart = Cart(**body.get("cart", {}))
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=e.errors())

    today = today_date()
    candidates = []

    for code, c in COUPONS.items():

        try:
            sd = c["startDate"] if isinstance(c["startDate"], date) else datetime.fromisoformat(c["startDate"]).date()
        except Exception:
            sd = today
        try:
            ed = c["endDate"] if isinstance(c["endDate"], date) else datetime.fromisoformat(c["endDate"]).date()
        except Exception:
            ed = today

        if not (sd <= today <= ed):
            continue

    
        uses = USAGE_RECORD.get(user.userId, {}).get(code, 0)
        if c.get("usageLimitPerUser") is not None and uses >= int(c["usageLimitPerUser"]):
            continue

   
        if c.get("eligibility"):
            try:
                elig = Eligibility(**c["eligibility"])
            except Exception:
               
                continue
            if not eligibility_matches(elig, user, cart):
                continue

        disc = compute_discount_amount(c, cart)
        if disc <= 0:
            continue

        candidates.append({"code": code, "coupon": c, "discount": round(disc,2), "endDate": ed})

    if not candidates:
        return {"best": None}


    candidates.sort(key=lambda x: (-x["discount"], x["endDate"], x["code"]))
    best = candidates[0]
    return {"best": {"code": best["code"], "discount": best["discount"], "coupon": best["coupon"]}}


def seed_demo():

    COUPONS["WELCOME100"] = {
        "code": "WELCOME100",
        "description": "Flat 100 off for new users - (demo)",
        "discountType": "FLAT",
        "discountValue": 100,
        "maxDiscountAmount": None,
        "startDate": date(2023,1,1),
        "endDate": date(2099,12,31),
        "usageLimitPerUser": 1,
        "eligibility": {"allowedUserTiers":["NEW"], "firstOrderOnly": True, "minCartValue": 0}
    }
   
    COUPONS["FEST10"] = {
        "code": "FEST10",
        "description": "10% off upto 200 on carts over 1000 (sample)",
        "discountType": "PERCENT",
        "discountValue": 10,
        "maxDiscountAmount": 200,
        "startDate": date(2023,1,1),
        "endDate": date(2099,12,31),
        "usageLimitPerUser": None,
        "eligibility": {"minCartValue": 1000}
    }

seed_demo()


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    print("Running app on port", port)
    print("Seed user:", SEED_USER["email"], SEED_USER["password"])
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
