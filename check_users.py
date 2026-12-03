#!/usr/bin/env python3
"""
Check users in the database
"""
import sqlite3
import sys
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

def check_users():
    """Check all users in the main database"""
    try:
        conn = sqlite3.connect('expenses.db')
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        
        # Get all users
        cur.execute("SELECT user_id, email, full_name, created_at FROM users")
        users = cur.fetchall()
        
        print(f"\n{'='*60}")
        print(f"Total users in database: {len(users)}")
        print(f"{'='*60}\n")
        
        if len(users) == 0:
            print("❌ No users found in database!")
            print("💡 You need to sign up first at: http://127.0.0.1:3000/signup.html")
        else:
            print("Users found:")
            for user in users:
                print(f"\n📧 Email: {user['email']}")
                print(f"   User ID: {user['user_id']}")
                print(f"   Name: {user['full_name'] or 'Not set'}")
                print(f"   Created: {user['created_at']}")
        
        conn.close()
        print(f"\n{'='*60}\n")
        
    except sqlite3.Error as e:
        print(f"❌ Database error: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    check_users()
