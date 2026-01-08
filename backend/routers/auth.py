"""
Authentication router
Handles signup, signin, signout, and user info
"""
from fastapi import APIRouter, HTTPException, Depends
from models.schemas import AuthSignup, AuthSignin, AuthResponse, UserResponse
from services.auth import signup_user, signin_user, signout_user, get_current_user, AuthUser

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/signup", response_model=AuthResponse)
async def signup(data: AuthSignup):
    """Register a new user with email and password"""
    result = await signup_user(data.email, data.password)
    return result


@router.post("/signin", response_model=AuthResponse)
async def signin(data: AuthSignin):
    """Sign in with email and password"""
    result = await signin_user(data.email, data.password)
    return result


@router.post("/signout")
async def signout(current_user: AuthUser = Depends(get_current_user)):
    """Sign out current user"""
    # Note: Supabase handles token invalidation
    return {"message": "Signed out successfully"}


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: AuthUser = Depends(get_current_user)):
    """Get current user info"""
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        metadata=current_user.metadata
    )
