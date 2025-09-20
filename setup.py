#!/usr/bin/env python3
"""
Setup script for the Mock Bank API
"""
import subprocess
import sys
import os

def install_dependencies():
    """Install required dependencies"""
    print("📦 Installing dependencies...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ Dependencies installed successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        return False

def run_tests():
    """Run the test suite"""
    print("\n🧪 Running tests...")
    try:
        subprocess.check_call([sys.executable, "run_tests.py"])
        print("✅ All tests passed!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Tests failed: {e}")
        return False

def main():
    """Main setup function"""
    print("🏦 Mock Bank API Setup")
    print("=" * 30)
    
    # Check if we're in the right directory
    if not os.path.exists("main.py"):
        print("❌ Please run this script from the project root directory")
        sys.exit(1)
    
    # Install dependencies
    if not install_dependencies():
        sys.exit(1)
    
    # Run tests
    if not run_tests():
        print("⚠️  Some tests failed, but you can still run the API")
    
    print("\n🚀 Setup complete!")
    print("\nTo start the API server, run:")
    print("   python main.py")
    print("\nTo run the demo, run:")
    print("   python demo.py")
    print("\nTo view API documentation, visit:")
    print("   http://localhost:8000/docs")

if __name__ == "__main__":
    main()
