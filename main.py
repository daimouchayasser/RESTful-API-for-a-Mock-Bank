from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from pydantic import BaseModel, EmailStr
from typing import List, Optional
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
import os

# Database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./bank.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Security setup
SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# Database Models
class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    accounts = relationship("Account", back_populates="owner")

class Account(Base):
    __tablename__ = "accounts"
    
    id = Column(Integer, primary_key=True, index=True)
    account_number = Column(String, unique=True, index=True, nullable=False)
    balance = Column(Float, default=0.0, nullable=False)
    account_type = Column(String, default="checking")
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    owner = relationship("User", back_populates="accounts")
    transactions = relationship("Transaction", back_populates="account")

class Transaction(Base):
    __tablename__ = "transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    amount = Column(Float, nullable=False)
    transaction_type = Column(String, nullable=False)  # "transfer", "deposit", "withdrawal"
    description = Column(Text)
    from_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    to_account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    account = relationship("Account", back_populates="transactions", foreign_keys=[account_id])

# Create tables
Base.metadata.create_all(bind=engine)

# Pydantic Models
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str

class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    created_at: datetime
    
    class Config:
        from_attributes = True

class AccountCreate(BaseModel):
    account_type: str = "checking"

class AccountResponse(BaseModel):
    id: int
    account_number: str
    balance: float
    account_type: str
    created_at: datetime
    
    class Config:
        from_attributes = True

class TransferRequest(BaseModel):
    from_account_id: int
    to_account_id: int
    amount: float
    description: Optional[str] = None

class TransferResponse(BaseModel):
    transaction_id: int
    from_account_id: int
    to_account_id: int
    amount: float
    description: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True

class BalanceResponse(BaseModel):
    account_id: int
    account_number: str
    balance: float
    account_type: str

class StatementResponse(BaseModel):
    account_id: int
    account_number: str
    transactions: List[dict]
    total_transactions: int

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

# Utility functions
def get_password_hash(password: str):
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str):
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
        token_data = TokenData(email=email)
    except JWTError:
        raise credentials_exception
    
    user = db.query(User).filter(User.email == token_data.email).first()
    if user is None:
        raise credentials_exception
    return user

# FastAPI app
app = FastAPI(
    title="Mock Bank API",
    description="A RESTful API for a mock banking system",
    version="1.0.0"
)

# Authentication endpoints
@app.post("/register", response_model=UserResponse)
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    # Check if user already exists
    db_user = db.query(User).filter(User.email == user.email).first()
    if db_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )
    
    # Create new user
    hashed_password = get_password_hash(user.password)
    db_user = User(
        email=user.email,
        hashed_password=hashed_password,
        full_name=user.full_name
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    # Create a default account for the user
    account = Account(
        account_number=f"ACC{db_user.id:06d}",
        user_id=db_user.id,
        account_type="checking"
    )
    db.add(account)
    db.commit()
    
    return db_user

@app.post("/login", response_model=Token)
def login_user(email: str, password: str, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

# Account endpoints
@app.get("/account/{account_id}/balance", response_model=BalanceResponse)
def get_account_balance(account_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = db.query(Account).filter(Account.id == account_id, Account.user_id == current_user.id).first()
    if not account:
        raise HTTPException(
            status_code=404,
            detail="Account not found or access denied"
        )
    
    return BalanceResponse(
        account_id=account.id,
        account_number=account.account_number,
        balance=account.balance,
        account_type=account.account_type
    )

@app.get("/account/{account_id}/statement", response_model=StatementResponse)
def get_account_statement(account_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = db.query(Account).filter(Account.id == account_id, Account.user_id == current_user.id).first()
    if not account:
        raise HTTPException(
            status_code=404,
            detail="Account not found or access denied"
        )
    
    transactions = db.query(Transaction).filter(Transaction.account_id == account_id).order_by(Transaction.created_at.desc()).all()
    
    transaction_list = []
    for transaction in transactions:
        transaction_dict = {
            "id": transaction.id,
            "amount": transaction.amount,
            "transaction_type": transaction.transaction_type,
            "description": transaction.description,
            "from_account_id": transaction.from_account_id,
            "to_account_id": transaction.to_account_id,
            "created_at": transaction.created_at
        }
        transaction_list.append(transaction_dict)
    
    return StatementResponse(
        account_id=account.id,
        account_number=account.account_number,
        transactions=transaction_list,
        total_transactions=len(transaction_list)
    )

# Transfer endpoint
@app.post("/transfer", response_model=TransferResponse)
def transfer_money(transfer: TransferRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Validate accounts belong to current user
    from_account = db.query(Account).filter(
        Account.id == transfer.from_account_id, 
        Account.user_id == current_user.id
    ).first()
    
    if not from_account:
        raise HTTPException(
            status_code=404,
            detail="Source account not found or access denied"
        )
    
    to_account = db.query(Account).filter(Account.id == transfer.to_account_id).first()
    if not to_account:
        raise HTTPException(
            status_code=404,
            detail="Destination account not found"
        )
    
    # Check if source account has sufficient balance
    if from_account.balance < transfer.amount:
        raise HTTPException(
            status_code=400,
            detail="Insufficient balance"
        )
    
    # Validate amount
    if transfer.amount <= 0:
        raise HTTPException(
            status_code=400,
            detail="Transfer amount must be positive"
        )
    
    # Perform transfer
    try:
        # Update balances
        from_account.balance -= transfer.amount
        to_account.balance += transfer.amount
        
        # Create transaction records
        from_transaction = Transaction(
            amount=-transfer.amount,
            transaction_type="transfer",
            description=transfer.description or f"Transfer to account {to_account.account_number}",
            from_account_id=transfer.from_account_id,
            to_account_id=transfer.to_account_id,
            account_id=transfer.from_account_id
        )
        
        to_transaction = Transaction(
            amount=transfer.amount,
            transaction_type="transfer",
            description=transfer.description or f"Transfer from account {from_account.account_number}",
            from_account_id=transfer.from_account_id,
            to_account_id=transfer.to_account_id,
            account_id=transfer.to_account_id
        )
        
        db.add(from_transaction)
        db.add(to_transaction)
        db.commit()
        
        return TransferResponse(
            transaction_id=from_transaction.id,
            from_account_id=transfer.from_account_id,
            to_account_id=transfer.to_account_id,
            amount=transfer.amount,
            description=transfer.description,
            created_at=from_transaction.created_at
        )
        
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Transfer failed"
        )

# Health check endpoint
@app.get("/health")
def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
