import pytest
import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from main import app, get_db, Base, User, Account, Transaction
from passlib.context import CryptContext

# Test database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_accounts.db"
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
def authenticated_user(client):
    """Create an authenticated user for testing"""
    user_data = {
        "email": "accountuser@test.com",
        "password": "password123",
        "full_name": "Account User"
    }
    
    # Register user
    register_response = client.post("/register", json=user_data)
    assert register_response.status_code == 200
    
    # Login
    login_response = client.post("/login", data={
        "email": "accountuser@test.com",
        "password": "password123"
    })
    assert login_response.status_code == 200
    
    token = login_response.json()["access_token"]
    
    # Get account ID
    db = next(override_get_db())
    user = db.query(User).filter(User.email == "accountuser@test.com").first()
    account = db.query(Account).filter(Account.user_id == user.id).first()
    db.close()
    
    return {
        "token": token,
        "user_id": user.id,
        "account_id": account.id,
        "account_number": account.account_number
    }

class TestAccountEndpoints:
    
    def test_get_account_balance_success(self, client, authenticated_user):
        """Test successful balance retrieval"""
        headers = {"Authorization": f"Bearer {authenticated_user['token']}"}
        
        response = client.get(
            f"/account/{authenticated_user['account_id']}/balance",
            headers=headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["account_id"] == authenticated_user["account_id"]
        assert data["account_number"] == authenticated_user["account_number"]
        assert "balance" in data
        assert "account_type" in data
    
    def test_get_account_balance_unauthorized(self, client, authenticated_user):
        """Test balance retrieval with unauthorized access"""
        # Create another user
        other_user_data = {
            "email": "otheruser@test.com",
            "password": "password123",
            "full_name": "Other User"
        }
        
        client.post("/register", json=other_user_data)
        other_login = client.post("/login", data={
            "email": "otheruser@test.com",
            "password": "password123"
        })
        other_token = other_login.json()["access_token"]
        
        # Try to access first user's account with second user's token
        headers = {"Authorization": f"Bearer {other_token}"}
        response = client.get(
            f"/account/{authenticated_user['account_id']}/balance",
            headers=headers
        )
        
        assert response.status_code == 404
        assert "Account not found or access denied" in response.json()["detail"]
    
    def test_get_account_balance_nonexistent_account(self, client, authenticated_user):
        """Test balance retrieval for non-existent account"""
        headers = {"Authorization": f"Bearer {authenticated_user['token']}"}
        
        response = client.get("/account/99999/balance", headers=headers)
        
        assert response.status_code == 404
        assert "Account not found or access denied" in response.json()["detail"]
    
    def test_get_account_statement_success(self, client, authenticated_user):
        """Test successful statement retrieval"""
        headers = {"Authorization": f"Bearer {authenticated_user['token']}"}
        
        response = client.get(
            f"/account/{authenticated_user['account_id']}/statement",
            headers=headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["account_id"] == authenticated_user["account_id"]
        assert data["account_number"] == authenticated_user["account_number"]
        assert "transactions" in data
        assert "total_transactions" in data
        assert isinstance(data["transactions"], list)
    
    def test_get_account_statement_with_transactions(self, client, authenticated_user):
        """Test statement retrieval with transactions"""
        headers = {"Authorization": f"Bearer {authenticated_user['token']}"}
        
        # Add some transactions to the account
        db = next(override_get_db())
        
        # Create a deposit transaction
        deposit_transaction = Transaction(
            amount=500.0,
            transaction_type="deposit",
            description="Initial deposit",
            account_id=authenticated_user["account_id"]
        )
        
        # Create a withdrawal transaction
        withdrawal_transaction = Transaction(
            amount=-100.0,
            transaction_type="withdrawal",
            description="ATM withdrawal",
            account_id=authenticated_user["account_id"]
        )
        
        db.add(deposit_transaction)
        db.add(withdrawal_transaction)
        db.commit()
        db.close()
        
        # Get statement
        response = client.get(
            f"/account/{authenticated_user['account_id']}/statement",
            headers=headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["total_transactions"] >= 2
        
        # Check that transactions are ordered by created_at desc
        transactions = data["transactions"]
        if len(transactions) > 1:
            for i in range(len(transactions) - 1):
                assert transactions[i]["created_at"] >= transactions[i + 1]["created_at"]
    
    def test_get_account_statement_unauthorized(self, client, authenticated_user):
        """Test statement retrieval with unauthorized access"""
        # Create another user
        other_user_data = {
            "email": "statementuser@test.com",
            "password": "password123",
            "full_name": "Statement User"
        }
        
        client.post("/register", json=other_user_data)
        other_login = client.post("/login", data={
            "email": "statementuser@test.com",
            "password": "password123"
        })
        other_token = other_login.json()["access_token"]
        
        # Try to access first user's statement with second user's token
        headers = {"Authorization": f"Bearer {other_token}"}
        response = client.get(
            f"/account/{authenticated_user['account_id']}/statement",
            headers=headers
        )
        
        assert response.status_code == 404
        assert "Account not found or access denied" in response.json()["detail"]
    
    def test_get_account_statement_nonexistent_account(self, client, authenticated_user):
        """Test statement retrieval for non-existent account"""
        headers = {"Authorization": f"Bearer {authenticated_user['token']}"}
        
        response = client.get("/account/99999/statement", headers=headers)
        
        assert response.status_code == 404
        assert "Account not found or access denied" in response.json()["detail"]
    
    def test_account_creation_on_registration(self, client):
        """Test that an account is created when user registers"""
        user_data = {
            "email": "newaccount@test.com",
            "password": "password123",
            "full_name": "New Account User"
        }
        
        response = client.post("/register", json=user_data)
        assert response.status_code == 200
        
        # Login to get token
        login_response = client.post("/login", data={
            "email": "newaccount@test.com",
            "password": "password123"
        })
        assert login_response.status_code == 200
        
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Get user's account
        db = next(override_get_db())
        user = db.query(User).filter(User.email == "newaccount@test.com").first()
        account = db.query(Account).filter(Account.user_id == user.id).first()
        db.close()
        
        assert account is not None
        assert account.balance == 0.0
        assert account.account_type == "checking"
        assert account.account_number.startswith("ACC")
        
        # Test that we can access the account
        balance_response = client.get(
            f"/account/{account.id}/balance",
            headers=headers
        )
        assert balance_response.status_code == 200

if __name__ == "__main__":
    pytest.main([__file__])
