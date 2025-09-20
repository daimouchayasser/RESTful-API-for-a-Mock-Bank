import pytest
import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from main import app, get_db, Base, User, Account, Transaction
from passlib.context import CryptContext

# Test database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_bank.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(scope="module")
def client():
    # Create test database
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    # Clean up
    Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="module")
def test_users_and_accounts(client):
    """Create test users and accounts for testing"""
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    
    # Create test users
    user1_data = {
        "email": "user1@test.com",
        "password": "password123",
        "full_name": "Test User 1"
    }
    
    user2_data = {
        "email": "user2@test.com", 
        "password": "password123",
        "full_name": "Test User 2"
    }
    
    # Register users
    response1 = client.post("/register", json=user1_data)
    response2 = client.post("/register", json=user2_data)
    
    assert response1.status_code == 200
    assert response2.status_code == 200
    
    # Login to get tokens
    login1 = client.post("/login", data={"email": "user1@test.com", "password": "password123"})
    login2 = client.post("/login", data={"email": "user2@test.com", "password": "password123"})
    
    assert login1.status_code == 200
    assert login2.status_code == 200
    
    token1 = login1.json()["access_token"]
    token2 = login2.json()["access_token"]
    
    # Get account IDs
    db = next(override_get_db())
    user1 = db.query(User).filter(User.email == "user1@test.com").first()
    user2 = db.query(User).filter(User.email == "user2@test.com").first()
    
    account1 = db.query(Account).filter(Account.user_id == user1.id).first()
    account2 = db.query(Account).filter(Account.user_id == user2.id).first()
    
    # Add some initial balance to account1
    account1.balance = 1000.0
    db.commit()
    db.close()
    
    return {
        "user1_token": token1,
        "user2_token": token2,
        "account1_id": account1.id,
        "account2_id": account2.id,
        "account1_number": account1.account_number,
        "account2_number": account2.account_number
    }

class TestTransferEndpoint:
    
    def test_successful_transfer(self, client, test_users_and_accounts):
        """Test successful transfer between accounts"""
        headers = {"Authorization": f"Bearer {test_users_and_accounts['user1_token']}"}
        
        transfer_data = {
            "from_account_id": test_users_and_accounts["account1_id"],
            "to_account_id": test_users_and_accounts["account2_id"],
            "amount": 100.0,
            "description": "Test transfer"
        }
        
        response = client.post("/transfer", json=transfer_data, headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["from_account_id"] == test_users_and_accounts["account1_id"]
        assert data["to_account_id"] == test_users_and_accounts["account2_id"]
        assert data["amount"] == 100.0
        assert data["description"] == "Test transfer"
        assert "transaction_id" in data
        assert "created_at" in data
        
        # Verify balances were updated
        balance_response = client.get(
            f"/account/{test_users_and_accounts['account1_id']}/balance",
            headers=headers
        )
        assert balance_response.status_code == 200
        assert balance_response.json()["balance"] == 900.0
        
        # Verify destination account balance (using user2's token)
        headers2 = {"Authorization": f"Bearer {test_users_and_accounts['user2_token']}"}
        balance_response2 = client.get(
            f"/account/{test_users_and_accounts['account2_id']}/balance",
            headers=headers2
        )
        assert balance_response2.status_code == 200
        assert balance_response2.json()["balance"] == 100.0
    
    def test_transfer_insufficient_balance(self, client, test_users_and_accounts):
        """Test transfer with insufficient balance"""
        headers = {"Authorization": f"Bearer {test_users_and_accounts['user1_token']}"}
        
        transfer_data = {
            "from_account_id": test_users_and_accounts["account1_id"],
            "to_account_id": test_users_and_accounts["account2_id"],
            "amount": 2000.0,  # More than available balance
            "description": "Test transfer"
        }
        
        response = client.post("/transfer", json=transfer_data, headers=headers)
        
        assert response.status_code == 400
        assert "Insufficient balance" in response.json()["detail"]
    
    def test_transfer_negative_amount(self, client, test_users_and_accounts):
        """Test transfer with negative amount"""
        headers = {"Authorization": f"Bearer {test_users_and_accounts['user1_token']}"}
        
        transfer_data = {
            "from_account_id": test_users_and_accounts["account1_id"],
            "to_account_id": test_users_and_accounts["account2_id"],
            "amount": -50.0,
            "description": "Test transfer"
        }
        
        response = client.post("/transfer", json=transfer_data, headers=headers)
        
        assert response.status_code == 400
        assert "Transfer amount must be positive" in response.json()["detail"]
    
    def test_transfer_zero_amount(self, client, test_users_and_accounts):
        """Test transfer with zero amount"""
        headers = {"Authorization": f"Bearer {test_users_and_accounts['user1_token']}"}
        
        transfer_data = {
            "from_account_id": test_users_and_accounts["account1_id"],
            "to_account_id": test_users_and_accounts["account2_id"],
            "amount": 0.0,
            "description": "Test transfer"
        }
        
        response = client.post("/transfer", json=transfer_data, headers=headers)
        
        assert response.status_code == 400
        assert "Transfer amount must be positive" in response.json()["detail"]
    
    def test_transfer_to_nonexistent_account(self, client, test_users_and_accounts):
        """Test transfer to non-existent account"""
        headers = {"Authorization": f"Bearer {test_users_and_accounts['user1_token']}"}
        
        transfer_data = {
            "from_account_id": test_users_and_accounts["account1_id"],
            "to_account_id": 99999,  # Non-existent account
            "amount": 100.0,
            "description": "Test transfer"
        }
        
        response = client.post("/transfer", json=transfer_data, headers=headers)
        
        assert response.status_code == 404
        assert "Destination account not found" in response.json()["detail"]
    
    def test_transfer_from_nonexistent_account(self, client, test_users_and_accounts):
        """Test transfer from non-existent account"""
        headers = {"Authorization": f"Bearer {test_users_and_accounts['user1_token']}"}
        
        transfer_data = {
            "from_account_id": 99999,  # Non-existent account
            "to_account_id": test_users_and_accounts["account2_id"],
            "amount": 100.0,
            "description": "Test transfer"
        }
        
        response = client.post("/transfer", json=transfer_data, headers=headers)
        
        assert response.status_code == 404
        assert "Source account not found or access denied" in response.json()["detail"]
    
    def test_transfer_unauthorized_access(self, client, test_users_and_accounts):
        """Test transfer with unauthorized access to account"""
        # User1 tries to transfer from User2's account
        headers = {"Authorization": f"Bearer {test_users_and_accounts['user1_token']}"}
        
        transfer_data = {
            "from_account_id": test_users_and_accounts["account2_id"],  # User2's account
            "to_account_id": test_users_and_accounts["account1_id"],
            "amount": 100.0,
            "description": "Test transfer"
        }
        
        response = client.post("/transfer", json=transfer_data, headers=headers)
        
        assert response.status_code == 404
        assert "Source account not found or access denied" in response.json()["detail"]
    
    def test_transfer_without_authentication(self, client, test_users_and_accounts):
        """Test transfer without authentication token"""
        transfer_data = {
            "from_account_id": test_users_and_accounts["account1_id"],
            "to_account_id": test_users_and_accounts["account2_id"],
            "amount": 100.0,
            "description": "Test transfer"
        }
        
        response = client.post("/transfer", json=transfer_data)
        
        assert response.status_code == 403  # Forbidden due to missing auth
    
    def test_transfer_with_invalid_token(self, client, test_users_and_accounts):
        """Test transfer with invalid authentication token"""
        headers = {"Authorization": "Bearer invalid_token"}
        
        transfer_data = {
            "from_account_id": test_users_and_accounts["account1_id"],
            "to_account_id": test_users_and_accounts["account2_id"],
            "amount": 100.0,
            "description": "Test transfer"
        }
        
        response = client.post("/transfer", json=transfer_data, headers=headers)
        
        assert response.status_code == 401
        assert "Could not validate credentials" in response.json()["detail"]
    
    def test_transfer_creates_transaction_records(self, client, test_users_and_accounts):
        """Test that transfer creates proper transaction records"""
        headers = {"Authorization": f"Bearer {test_users_and_accounts['user1_token']}"}
        
        transfer_data = {
            "from_account_id": test_users_and_accounts["account1_id"],
            "to_account_id": test_users_and_accounts["account2_id"],
            "amount": 50.0,
            "description": "Test transaction records"
        }
        
        response = client.post("/transfer", json=transfer_data, headers=headers)
        assert response.status_code == 200
        
        # Check transaction records in source account statement
        statement_response = client.get(
            f"/account/{test_users_and_accounts['account1_id']}/statement",
            headers=headers
        )
        assert statement_response.status_code == 200
        
        transactions = statement_response.json()["transactions"]
        assert len(transactions) >= 1
        
        # Find the transfer transaction
        transfer_transaction = next(
            (t for t in transactions if t["amount"] == -50.0 and t["transaction_type"] == "transfer"),
            None
        )
        assert transfer_transaction is not None
        assert transfer_transaction["from_account_id"] == test_users_and_accounts["account1_id"]
        assert transfer_transaction["to_account_id"] == test_users_and_accounts["account2_id"]
        assert transfer_transaction["description"] == "Test transaction records"
    
    def test_transfer_without_description(self, client, test_users_and_accounts):
        """Test transfer without description (should use default)"""
        headers = {"Authorization": f"Bearer {test_users_and_accounts['user1_token']}"}
        
        transfer_data = {
            "from_account_id": test_users_and_accounts["account1_id"],
            "to_account_id": test_users_and_accounts["account2_id"],
            "amount": 25.0
            # No description provided
        }
        
        response = client.post("/transfer", json=transfer_data, headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "Transfer to account" in data["description"]
        assert test_users_and_accounts["account2_number"] in data["description"]

if __name__ == "__main__":
    pytest.main([__file__])
