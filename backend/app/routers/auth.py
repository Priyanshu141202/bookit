from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.rate_limit import rate_limit
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models import Business, User
from app.schemas.auth import BusinessSignup, CustomerSignup, TokenOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_for(user: User, business: Business) -> TokenOut:
    return TokenOut(
        access_token=create_access_token(user.id, user.business_id, user.role),
        role=user.role,
        business_slug=business.slug,
    )


@router.post(
    "/signup-business",
    response_model=TokenOut,
    status_code=201,
    dependencies=[Depends(rate_limit(10, 60))],
)
def signup_business(body: BusinessSignup, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(Business).where(Business.slug == body.slug)):
        raise HTTPException(409, "That business link is already taken")
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    business = Business(name=body.business_name, slug=body.slug, timezone=body.timezone)
    db.add(business)
    db.flush()
    owner = User(
        business_id=business.id,
        email=email,
        hashed_password=hash_password(body.password),
        full_name=body.owner_name,
        role="owner",
    )
    db.add(owner)
    db.commit()
    return _token_for(owner, business)


@router.post(
    "/signup-customer",
    response_model=TokenOut,
    status_code=201,
    dependencies=[Depends(rate_limit(10, 60))],
)
def signup_customer(body: CustomerSignup, db: Session = Depends(get_db)):
    business = db.scalar(select(Business).where(Business.slug == body.business_slug))
    if business is None:
        raise HTTPException(404, "Business not found")
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    customer = User(
        business_id=business.id,
        email=email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        role="customer",
    )
    db.add(customer)
    db.commit()
    return _token_for(customer, business)


@router.post("/login", response_model=TokenOut, dependencies=[Depends(rate_limit(10, 60))])
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if user is None or not user.is_active or not verify_password(form.password, user.hashed_password):
        raise HTTPException(401, "Wrong email or password")
    business = db.get(Business, user.business_id)
    return _token_for(user, business)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    business = db.get(Business, user.business_id)
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        business_id=business.id,
        business_slug=business.slug,
        business_name=business.name,
        timezone=business.timezone,
    )
