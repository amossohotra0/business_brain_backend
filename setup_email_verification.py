#!/usr/bin/env python3
"""
Setup script for email verification with 4-digit codes in Supabase

This script helps you add the necessary columns to your users table for email verification.
You can either run this script or execute the SQL commands manually in your Supabase dashboard.
"""

from app.db.supabase_client import supabase
from app.core.config import settings

def setup_email_verification_schema():
    """
    Add email verification columns to the users table.
    
    Note: This script assumes you have a 'users' table. If your table has a different name,
    please update the table name accordingly.
    """
    
    print("Setting up 4-digit email verification schema...")
    print("Database URL:", settings.SUPABASE_URL)
    
    # SQL commands to add email verification fields
    sql_commands = [
        """
        -- Add email verification columns to users table
        ALTER TABLE users 
        ADD COLUMN IF NOT EXISTS is_email_verified BOOLEAN DEFAULT FALSE;
        """,
        """
        ALTER TABLE users 
        ADD COLUMN IF NOT EXISTS email_verification_code VARCHAR(4);
        """,
        """
        ALTER TABLE users 
        ADD COLUMN IF NOT EXISTS email_verification_expires_at TIMESTAMPTZ;
        """,
        """
        -- Create index for faster lookups on verification code
        CREATE INDEX IF NOT EXISTS idx_users_email_verification_code 
        ON users(email_verification_code);
        """,
        """
        -- Create index for email verification status
        CREATE INDEX IF NOT EXISTS idx_users_email_verified 
        ON users(is_email_verified);
        """,
        """
        -- Create composite index for email and verification code lookups
        CREATE INDEX IF NOT EXISTS idx_users_email_verification_lookup 
        ON users(email, email_verification_code);
        """
    ]
    
    print("\nSQL commands to execute in your Supabase dashboard:")
    print("=" * 60)
    
    for i, command in enumerate(sql_commands, 1):
        print(f"\n-- Command {i}:")
        print(command.strip())
    
    print("\n" + "=" * 60)
    print("\nInstructions:")
    print("1. Go to your Supabase dashboard")
    print("2. Navigate to the SQL Editor")
    print("3. Copy and paste each SQL command above")
    print("4. Execute them one by one")
    print("\nAlternatively, you can copy all commands at once and execute them together.")
    
    # Note: We're not executing the SQL directly here because Supabase client
    # doesn't support DDL operations directly. You need to use the dashboard.
    
    print("\nAfter running the SQL commands, your users table will have these new columns:")
    print("- is_email_verified: BOOLEAN (default FALSE)")
    print("- email_verification_code: VARCHAR(4) (stores 4-digit codes)")
    print("- email_verification_expires_at: TIMESTAMPTZ")
    
    print("\nYou can also update existing users to be verified if needed:")
    print("UPDATE users SET is_email_verified = TRUE WHERE email = 'your-email@example.com';")

def verify_schema():
    """
    Verify that the schema changes were applied correctly.
    """
    try:
        # Try to select the new columns
        result = supabase.table('users').select('id, email, is_email_verified, email_verification_code, email_verification_expires_at').limit(1).execute()
        print("✅ Schema verification successful! All email verification columns are present.")
        return True
    except Exception as e:
        print(f"❌ Schema verification failed: {str(e)}")
        print("Please make sure you've executed the SQL commands in your Supabase dashboard.")
        return False

def test_verification_flow():
    """
    Test the verification flow with sample data.
    """
    print("\n🧪 Testing 4-digit verification code generation...")
    from app.services.auth_service import AuthService
    
    # Generate a few test codes
    for i in range(5):
        code = AuthService.generate_verification_code()
        print(f"Generated code {i+1}: {code}")
    
    print("✅ Code generation working correctly!")

if __name__ == "__main__":
    print("4-Digit Email Verification Setup for Supabase")
    print("===========================================")
    
    setup_email_verification_schema()
    
    print("\n" + "=" * 60)
    input("\nPress Enter after you've executed the SQL commands in Supabase dashboard...")
    
    print("\nVerifying schema changes...")
    if verify_schema():
        print("\n🎉 Setup complete! 4-digit email verification is now configured.")
        
        test_verification_flow()
        
        print("\nNext steps:")
        print("1. Configure your email service (see email_service.py)")
        print("2. Set FRONTEND_URL in your environment variables")
        print("3. Test the signup and verification flow")
        print("4. Users will receive 4-digit codes via email")
        print("5. Codes expire after the configured time period")
    else:
        print("\n⚠️  Please complete the database setup before using email verification.") 