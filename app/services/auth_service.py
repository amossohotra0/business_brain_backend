from typing import Optional, Dict, Any
from fastapi import HTTPException, status
from app.db.supabase_client import supabase
from app.core.security import get_password_hash, verify_password, create_access_token
from app.models.user import UserCreate, UserLogin
from app.services.email_service import EmailService
from datetime import timedelta, datetime
from app.core.config import settings
import random

class AuthService:
    
    @staticmethod
    def generate_verification_code() -> str:
        """Generate a 4-digit verification code."""
        return str(random.randint(1000, 9999))
    
    @staticmethod
    async def create_user(user_data: UserCreate) -> Dict[str, Any]:
        """Create a new user in the database with email verification pending."""
        try:
            # Check if user already exists
            existing_user = supabase.table('users').select('email').eq('email', user_data.email).execute()
            
            if existing_user.data:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email already registered"
                )
            
            # Hash the password
            hashed_password = get_password_hash(user_data.password)
            
            # Create user data
            user_dict = {
                'email': user_data.email,
                'full_name': user_data.full_name,
                'hashed_password': hashed_password,
                'is_active': True,
                'is_email_verified': False
            }
            
            # Insert user into database
            result = supabase.table('users').insert(user_dict).execute()
            
            if result.data:
                user = result.data[0]
                # Generate 4-digit verification code and persist in user_otps
                verification_code = AuthService.generate_verification_code()
                otp_created_at = datetime.utcnow()
                otp_expires_at = otp_created_at + timedelta(minutes=2)

                # Ensure only one active OTP per user by clearing existing OTPs
                try:
                    supabase.table('user_otps').delete().eq('user_id', user['id']).execute()
                except Exception:
                    # Best-effort cleanup; continue even if table empty or not existing
                    pass

                # Create OTP row
                try:
                    supabase.table('user_otps').insert({
                        'user_id': user['id'],
                        'otp': verification_code,
                        'created_at': otp_created_at.isoformat(),
                        'expired_at': otp_expires_at.isoformat()
                    }).execute()
                except Exception as otp_e:
                    # If OTP persistence fails, surface as server error
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail=f"Failed to persist verification OTP: {str(otp_e)}"
                    )

                # Send verification email using EmailService
                email_sent = await EmailService.send_verification_email(
                    user_data.email,
                    verification_code,
                    user_data.full_name
                )
                
                if not email_sent:
                    # Log warning but don't fail the registration
                    print(f"Warning: Failed to send verification email to {user_data.email}")
                
                # Remove sensitive data from response
                user.pop('hashed_password', None)
                return user
            else:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to create user"
                )
                
        except Exception as e:
            if isinstance(e, HTTPException):
                raise e
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}"
            )
    
    @staticmethod
    async def verify_email(email: str, verification_code: str) -> Dict[str, Any]:
        """Verify email with the provided 4-digit code."""
        try:
            # Get user by email first
            user_result = supabase.table('users').select('*').eq('email', email).execute()
            if not user_result.data:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )
            user = user_result.data[0]

            # Find OTP for this user matching the provided code (latest first)
            otp_result = supabase\
                .table('user_otps')\
                .select('*')\
                .eq('user_id', user['id'])\
                .eq('otp', verification_code)\
                .order('created_at', desc=True)\
                .limit(1)\
                .execute()

            if not otp_result.data:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid verification code"
                )

            otp_row = otp_result.data[0]

            # Check expiry using expired_at column if present; fallback to created_at + TTL
            expires_at = None
            if otp_row.get('expired_at'):
                try:
                    expires_at = datetime.fromisoformat(str(otp_row['expired_at']).replace('Z', '+00:00'))
                except Exception:
                    expires_at = None
            if expires_at is None:
                try:
                    created_at = datetime.fromisoformat(str(otp_row['created_at']).replace('Z', '+00:00'))
                    expires_at = created_at + timedelta(hours=settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS)
                except Exception:
                    expires_at = datetime.utcnow()

            if datetime.utcnow() > expires_at:
                # Delete expired OTP and inform client
                try:
                    supabase.table('user_otps').delete().eq('id', otp_row['id']).execute()
                except Exception:
                    pass
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Verification code has expired. Please request a new one."
                )

            # Update user as verified
            update_result = supabase.table('users').update({
                'is_email_verified': True,
            }).eq('id', user['id']).execute()
            
            if update_result.data:
                verified_user = update_result.data[0]
                
                # Delete the OTP after successful verification
                try:
                    supabase.table('user_otps').delete().eq('id', otp_row['id']).execute()
                except Exception:
                    pass

                # Send welcome email
                await EmailService.send_welcome_email(email, user.get('full_name'))
                
                verified_user.pop('hashed_password', None)
                return verified_user
            else:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to verify email"
                )
                
        except Exception as e:
            if isinstance(e, HTTPException):
                raise e
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Email verification error: {str(e)}"
            )
    
    @staticmethod
    async def resend_verification_email(email: str) -> bool:
        """Resend verification email to user."""
        try:
            # Get user
            result = supabase.table('users').select('*').eq('email', email).execute()
            
            if not result.data:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )
            
            user = result.data[0]
            
            # Check if already verified
            if user['is_email_verified']:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email is already verified"
                )
            
            # Clear any existing OTPs for this user
            try:
                supabase.table('user_otps').delete().eq('user_id', user['id']).execute()
            except Exception:
                pass

            # Generate new 4-digit verification code and insert into user_otps
            verification_code = AuthService.generate_verification_code()
            now_dt = datetime.utcnow()
            try:
                supabase.table('user_otps').insert({
                    'user_id': user['id'],
                    'otp': verification_code,
                    'created_at': now_dt.isoformat(),
                    'expired_at': (now_dt + timedelta(minutes=2)).isoformat()
                }).execute()
            except Exception as otp_e:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to persist verification OTP: {str(otp_e)}"
                )

            # Send verification email using EmailService
            return await EmailService.send_verification_email(
                email, 
                verification_code,
                user.get('full_name')
            )
                
        except Exception as e:
            if isinstance(e, HTTPException):
                raise e
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to resend verification email: {str(e)}"
            )
    
    @staticmethod
    async def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
        """Authenticate user and return user data if valid."""
        try:
            # Get user from database
            result = supabase.table('users').select('*').eq('email', email).execute()
            
            if not result.data:
                return None
            
            user = result.data[0]
            
            # Check if email is verified - ENFORCE EMAIL VERIFICATION
            if not user['is_email_verified']:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Email not verified. Please check your email and enter the 4-digit verification code."
                )
            
            # Verify password
            if not verify_password(password, user['hashed_password']):
                return None
            
            # Remove sensitive data from user data
            user.pop('hashed_password', None)
            return user
            
        except Exception as e:
            if isinstance(e, HTTPException):
                raise e
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Authentication error: {str(e)}"
            )
    
    @staticmethod
    async def login_user(user_data: UserLogin) -> Dict[str, Any]:
        """Login user and return access token."""
        user = await AuthService.authenticate_user(user_data.email, user_data.password)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Create access token
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user['email']}, 
            expires_delta=access_token_expires
        )
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": user
        }
    
    @staticmethod
    async def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
        """Get user by email."""
        try:
            result = supabase.table('users').select('*').eq('email', email).execute()
            
            if result.data:
                user = result.data[0]
                user.pop('hashed_password', None)
                user.pop('email_verification_code', None)
                return user
            return None
            
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {str(e)}"
            )