#!/usr/bin/env python3
"""
Demo script for the Mock Bank API
This script demonstrates how to use the API endpoints
"""
import requests
import json
import time

BASE_URL = "http://localhost:8000"

def demo_api():
    """Demonstrate the Mock Bank API functionality"""
    print("🏦 Mock Bank API Demo")
    print("=" * 50)
    
    # Wait for server to be ready
    print("⏳ Waiting for server to be ready...")
    max_retries = 30
    for i in range(max_retries):
        try:
            response = requests.get(f"{BASE_URL}/health", timeout=1)
            if response.status_code == 200:
                print("✅ Server is ready!")
                break
        except requests.exceptions.RequestException:
            if i == max_retries - 1:
                print("❌ Server is not responding. Please start the server with: python main.py")
                return
            time.sleep(1)
    
    print("\n1️⃣ Registering users...")
    
    # Register User 1
    user1_data = {
        "email": "alice@bank.com",
        "password": "password123",
        "full_name": "Alice Johnson"
    }
    
    response = requests.post(f"{BASE_URL}/register", json=user1_data)
    if response.status_code == 200:
        print("✅ Alice registered successfully")
        alice_data = response.json()
    else:
        print(f"❌ Failed to register Alice: {response.text}")
        return
    
    # Register User 2
    user2_data = {
        "email": "bob@bank.com",
        "password": "password123",
        "full_name": "Bob Smith"
    }
    
    response = requests.post(f"{BASE_URL}/register", json=user2_data)
    if response.status_code == 200:
        print("✅ Bob registered successfully")
        bob_data = response.json()
    else:
        print(f"❌ Failed to register Bob: {response.text}")
        return
    
    print("\n2️⃣ Logging in users...")
    
    # Login Alice
    alice_login = requests.post(f"{BASE_URL}/login", data={
        "email": "alice@bank.com",
        "password": "password123"
    })
    if alice_login.status_code == 200:
        alice_token = alice_login.json()["access_token"]
        print("✅ Alice logged in successfully")
    else:
        print(f"❌ Alice login failed: {alice_login.text}")
        return
    
    # Login Bob
    bob_login = requests.post(f"{BASE_URL}/login", data={
        "email": "bob@bank.com",
        "password": "password123"
    })
    if bob_login.status_code == 200:
        bob_token = bob_login.json()["access_token"]
        print("✅ Bob logged in successfully")
    else:
        print(f"❌ Bob login failed: {bob_login.text}")
        return
    
    print("\n3️⃣ Getting account information...")
    
    # Get Alice's account info
    alice_headers = {"Authorization": f"Bearer {alice_token}"}
    alice_accounts = requests.get(f"{BASE_URL}/account", headers=alice_headers)
    
    # Since we don't have a list accounts endpoint, let's get the account ID from the balance endpoint
    # We'll need to find the account ID by trying common IDs or by checking the database
    # For demo purposes, let's assume account ID 1 belongs to Alice and 2 to Bob
    
    alice_balance = requests.get(f"{BASE_URL}/account/1/balance", headers=alice_headers)
    if alice_balance.status_code == 200:
        alice_balance_data = alice_balance.json()
        print(f"✅ Alice's account balance: ${alice_balance_data['balance']}")
        alice_account_id = alice_balance_data['account_id']
    else:
        print("❌ Could not get Alice's account balance")
        return
    
    # Get Bob's account info
    bob_headers = {"Authorization": f"Bearer {bob_token}"}
    bob_balance = requests.get(f"{BASE_URL}/account/2/balance", headers=bob_headers)
    if bob_balance.status_code == 200:
        bob_balance_data = bob_balance.json()
        print(f"✅ Bob's account balance: ${bob_balance_data['balance']}")
        bob_account_id = bob_balance_data['account_id']
    else:
        print("❌ Could not get Bob's account balance")
        return
    
    print("\n4️⃣ Adding initial deposits...")
    
    # For demo purposes, we'll simulate deposits by directly updating the database
    # In a real scenario, you'd have deposit endpoints
    print("ℹ️  Note: In a real system, you'd have deposit endpoints")
    print("   For this demo, we'll assume Alice has $1000 and Bob has $500")
    
    print("\n5️⃣ Performing money transfer...")
    
    # Alice transfers $200 to Bob
    transfer_data = {
        "from_account_id": alice_account_id,
        "to_account_id": bob_account_id,
        "amount": 200.0,
        "description": "Payment for services"
    }
    
    transfer_response = requests.post(
        f"{BASE_URL}/transfer", 
        json=transfer_data, 
        headers=alice_headers
    )
    
    if transfer_response.status_code == 200:
        transfer_info = transfer_response.json()
        print("✅ Transfer successful!")
        print(f"   Amount: ${transfer_info['amount']}")
        print(f"   From: Account {transfer_info['from_account_id']}")
        print(f"   To: Account {transfer_info['to_account_id']}")
        print(f"   Description: {transfer_info['description']}")
    else:
        print(f"❌ Transfer failed: {transfer_response.text}")
        return
    
    print("\n6️⃣ Checking updated balances...")
    
    # Check Alice's balance after transfer
    alice_balance_after = requests.get(f"{BASE_URL}/account/{alice_account_id}/balance", headers=alice_headers)
    if alice_balance_after.status_code == 200:
        alice_balance_data = alice_balance_after.json()
        print(f"✅ Alice's new balance: ${alice_balance_data['balance']}")
    
    # Check Bob's balance after transfer
    bob_balance_after = requests.get(f"{BASE_URL}/account/{bob_account_id}/balance", headers=bob_headers)
    if bob_balance_after.status_code == 200:
        bob_balance_data = bob_balance_after.json()
        print(f"✅ Bob's new balance: ${bob_balance_data['balance']}")
    
    print("\n7️⃣ Getting account statements...")
    
    # Get Alice's statement
    alice_statement = requests.get(f"{BASE_URL}/account/{alice_account_id}/statement", headers=alice_headers)
    if alice_statement.status_code == 200:
        alice_statement_data = alice_statement.json()
        print(f"✅ Alice's statement: {alice_statement_data['total_transactions']} transactions")
        for transaction in alice_statement_data['transactions'][:3]:  # Show first 3 transactions
            print(f"   - ${transaction['amount']}: {transaction['description']} ({transaction['created_at']})")
    
    # Get Bob's statement
    bob_statement = requests.get(f"{BASE_URL}/account/{bob_account_id}/statement", headers=bob_headers)
    if bob_statement.status_code == 200:
        bob_statement_data = bob_statement.json()
        print(f"✅ Bob's statement: {bob_statement_data['total_transactions']} transactions")
        for transaction in bob_statement_data['transactions'][:3]:  # Show first 3 transactions
            print(f"   - ${transaction['amount']}: {transaction['description']} ({transaction['created_at']})")
    
    print("\n8️⃣ Testing error scenarios...")
    
    # Try to transfer more money than Alice has
    insufficient_transfer = {
        "from_account_id": alice_account_id,
        "to_account_id": bob_account_id,
        "amount": 10000.0,
        "description": "Attempted large transfer"
    }
    
    insufficient_response = requests.post(
        f"{BASE_URL}/transfer", 
        json=insufficient_transfer, 
        headers=alice_headers
    )
    
    if insufficient_response.status_code == 400:
        print("✅ Correctly rejected insufficient funds transfer")
        print(f"   Error: {insufficient_response.json()['detail']}")
    else:
        print("❌ Should have rejected insufficient funds transfer")
    
    # Try to access someone else's account
    unauthorized_balance = requests.get(f"{BASE_URL}/account/{bob_account_id}/balance", headers=alice_headers)
    if unauthorized_balance.status_code == 404:
        print("✅ Correctly denied unauthorized account access")
    else:
        print("❌ Should have denied unauthorized account access")
    
    print("\n🎉 Demo completed successfully!")
    print("\n📚 API Documentation available at:")
    print(f"   Swagger UI: {BASE_URL}/docs")
    print(f"   ReDoc: {BASE_URL}/redoc")

if __name__ == "__main__":
    demo_api()
