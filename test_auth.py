import pytest
import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from main import app, get_db, Base, User, Account
from passlib.context import CryptContext

# Test database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_auth.db"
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

class TestAuthentication:
    
    def test_user_registration_success(self, client):
        """Test successful user registration"""
        user_data = {
            "email": "newuser@test.com",
            "password": "password123",
            "full_name": "New User"
        }
        
        response = client.post("/register", json=user_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "newuser@test.com"
        assert data["full_name"] == "New User"
        assert "id" in data
        assert "created_at" in data
        assert "hashed_password" not in data  # Password should not be returned
    
    def test_user_registration_duplicate_email(self, client):
        """Test registration with duplicate email"""
        user_data = {
            "email": "duplicate@test.com",
            "password": "password123",
            "full_name": "Duplicate User"
        }
        
        # First registration should succeed
        response1 = client.post("/register", json=user_data)
        assert response1.status_code == 200
        
        # Second registration with same email should fail
        response2 = client.post("/register", json=user_data)
        assert response2.status_code == 400
        assert "Email already registered" in response2.json()["detail"]
    
    def test_user_login_success(self, client):
        """Test successful user login"""
        # First register a user
        user_data = {
            "email": "loginuser@test.com",
            "password": "password123",
            "full_name": "Login User"
        }
        
        register_response = client.post("/register", json=user_data)
        assert register_response.status_code == 200
        
        # Then login
        login_data = {
            "email": "loginuser@test.com",
            "password": "password123"
        }
        
        response = client.post("/login", data=login_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert len(data["access_token"]) > 0
    
    def test_user_login_wrong_password(self, client):
        """Test login with wrong password"""
        # First register a user
        user_data = {
            "email": "wrongpass@test.com",
            "password": "password123",
            "full_name": "Wrong Pass User"
        }
        
        register_response = client.post("/register", json=user_data)
        assert register_response.status_code == 200
        
        # Then login with wrong password
        login_data = {
            "email": "wrongpass@test.com",
            "password": "wrongpassword"
        }
        
        response = client.post("/login", data=login_data)
        
        assert response.status_code == 401
        assert "Incorrect email or password" in response.json()["detail"]
    
    def test_user_login_nonexistent_user(self, client):
        """Test login with non-existent user"""
        login_data = {
            "email": "nonexistent@test.com",
            "password": "password123"
        }
        
        response = client.post("/login", data=login_data)
        
        assert response.status_code == 401
        assert "Incorrect email or password" in response.json()["detail"]
    
    def test_protected_endpoint_without_token(self, client):
        """Test accessing protected endpoint without token"""
        response = client.get("/account/1/balance")
        
        assert response.status_code == 403  # Forbidden
    
    def test_protected_endpoint_with_invalid_token(self, client):
        """Test accessing protected endpoint with invalid token"""
        headers = {"Authorization": "Bearer invalid_token"}
        response = client.get("/account/1/balance", headers=headers)
        
        assert response.status_code == 401
        assert "Could not validate credentials" in response.json()["detail"]
    
    def test_protected_endpoint_with_valid_token(self, client):
        """Test accessing protected endpoint with valid token"""
        # Register and login
        user_data = {
            "email": "validtoken@test.com",
            "password": "password123",
            "full_name": "Valid Token User"
        }
        
        register_response = client.post("/register", json=user_data)
        assert register_response.status_code == 200
        
        login_response = client.post("/login", data={
            "email": "validtoken@test.com",
            "password": "password123"
        })
        assert login_response.status_code == 200
        
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Get user's account ID
        db = next(override_get_db())
        user = db.query(User).filter(User.email == "validtoken@test.com").first()
        account = db.query(Account).filter(Account.user_id == user.id).first()
        db.close()
        
        response = client.get(f"/account/{account.id}/balance", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "account_id" in data
        assert "balance" in data
        assert "account_number" in data

if __name__ == "__main__":
    pytest.main([__file__])
