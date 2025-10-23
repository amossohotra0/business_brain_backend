from fastapi import APIRouter, HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.services.auth_service import AuthService
from app.models.user import UserCreate, UserLogin
from app.schemas.auth import SignupRequest, LoginRequest, AuthResponse, MessageResponse, EmailVerificationConfirm as EmailVerificationConfirmSchema, ResendVerificationRequest as ResendVerificationRequestSchema
from app.core.security import verify_token

router = APIRouter(prefix="/auth", tags=["Authentication"])
security = HTTPBearer()

@router.post("/signup", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def signup(user_data: SignupRequest):
    """Register a new user and send email verification code."""
    user_create = UserCreate(**user_data.dict())
    user = await AuthService.create_user(user_create)
    
    return MessageResponse(message="User created successfully. Please check your email for a 4-digit verification code.")

@router.post("/verify-otp", response_model=MessageResponse)
async def verify_email(verification_data: EmailVerificationConfirmSchema):
    """Verify user email with 4-digit code."""
    verified_user = await AuthService.verify_email(
        verification_data.email, 
        verification_data.verification_code
    )
    
    return MessageResponse(message="Email verified successfully. You can now log in.")

@router.post("/resend-verification", response_model=MessageResponse)
async def resend_verification_email(request_data: ResendVerificationRequestSchema):
    """Resend 4-digit verification code to user."""
    success = await AuthService.resend_verification_email(request_data.email)
    
    if success:
        return MessageResponse(message="New verification code sent successfully. Please check your inbox.")
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send verification code"
        )

@router.post("/login", response_model=AuthResponse)
async def login(user_data: LoginRequest):
    """Login user and return access token."""
    user_login = UserLogin(**user_data.dict())
    result = await AuthService.login_user(user_login)
    
    return AuthResponse(
        access_token=result["access_token"],
        token_type=result["token_type"],
        user=result["user"]
    )

@router.get("/me", response_model=dict)
async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Get current user information."""
    try:
        # Verify token
        token_data = verify_token(credentials.credentials)
        email = token_data.get("sub")
        
        if not email:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )
        
        # Get user from database
        user = await AuthService.get_user_by_email(email)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        return user
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )

@router.post("/logout", response_model=MessageResponse)
async def logout():
    """Logout user (client-side token removal)."""
    return MessageResponse(message="Successfully logged out")