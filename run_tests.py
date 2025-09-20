#!/usr/bin/env python3
"""
Test runner for the Mock Bank API
"""
import subprocess
import sys
import os

def run_tests():
    """Run all test suites"""
    test_files = [
        "test_auth.py",
        "test_accounts.py", 
        "test_transfer.py"
    ]
    
    print("Running Mock Bank API Tests")
    print("=" * 50)
    
    all_passed = True
    
    for test_file in test_files:
        if not os.path.exists(test_file):
            print(f"❌ Test file {test_file} not found")
            all_passed = False
            continue
            
        print(f"\n🧪 Running {test_file}...")
        print("-" * 30)
        
        try:
            result = subprocess.run([
                sys.executable, "-m", "pytest", 
                test_file, 
                "-v", 
                "--tb=short"
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                print(f"✅ {test_file} - PASSED")
            else:
                print(f"❌ {test_file} - FAILED")
                print(result.stdout)
                print(result.stderr)
                all_passed = False
                
        except Exception as e:
            print(f"❌ Error running {test_file}: {e}")
            all_passed = False
    
    print("\n" + "=" * 50)
    if all_passed:
        print("🎉 All tests passed!")
    else:
        print("💥 Some tests failed!")
        sys.exit(1)

if __name__ == "__main__":
    run_tests()
