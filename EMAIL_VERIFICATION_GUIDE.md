# 4-Digit Email Verification with Supabase and FastAPI

This guide explains how to implement 4-digit email verification in your FastAPI application using Supabase.

## Overview

The email verification system includes:
- User registration with automatic 4-digit code generation
- Email verification with simple 4-digit code entry
- Resend verification code functionality
- Login protection (users must verify email before logging in)
- Flexible email service integration

## Database Setup

### 1. Add Email Verification Columns

Execute these SQL commands in your Supabase dashboard (SQL Editor):

```sql
-- Add email verification columns to users table
ALTER TABLE users 
ADD COLUMN IF NOT EXISTS is_email_verified BOOLEAN DEFAULT FALSE;

ALTER TABLE users 
ADD COLUMN IF NOT EXISTS email_verification_code VARCHAR(4);

ALTER TABLE users 
ADD COLUMN IF NOT EXISTS email_verification_expires_at TIMESTAMPTZ;

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_users_email_verification_code 
ON users(email_verification_code);

CREATE INDEX IF NOT EXISTS idx_users_email_verified 
ON users(is_email_verified);

CREATE INDEX IF NOT EXISTS idx_users_email_verification_lookup 
ON users(email, email_verification_code);
```

### 2. Run Setup Script (Optional)

You can use the provided setup script:

```bash
python setup_email_verification.py
```

## Environment Variables

Add these to your `.env` file:

```env
# Email Verification Settings
FRONTEND_URL=http://localhost:3000
EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS=24

# Optional: Email Service Configuration
SENDGRID_API_KEY=your_sendgrid_key
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password
```

## API Endpoints

### 1. User Signup
```http
POST /auth/signup
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "securepassword",
  "full_name": "John Doe"
}
```

**Response:**
```json
{
  "message": "User created successfully. Please check your email for a 4-digit verification code."
}
```

### 2. Email Verification
```http
POST /auth/verify-email
Content-Type: application/json

{
  "email": "user@example.com",
  "verification_code": "1234"
}
```

**Response:**
```json
{
  "message": "Email verified successfully. You can now log in."
}
```

### 3. Resend Verification Code
```http
POST /auth/resend-verification
Content-Type: application/json

{
  "email": "user@example.com"
}
```

**Response:**
```json
{
  "message": "New verification code sent successfully. Please check your inbox."
}
```

### 4. User Login
```http
POST /auth/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "securepassword"
}
```

**Success Response (verified email):**
```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "token_type": "bearer",
  "user": {
    "id": "123",
    "email": "user@example.com",
    "full_name": "John Doe",
    "is_email_verified": true
  }
}
```

**Error Response (unverified email):**
```json
{
  "detail": "Email not verified. Please check your email and enter the 4-digit verification code."
}
```

## Email Service Configuration

### Option 1: Development Mode (Default)

In development, verification codes are logged to the console:

```
📧 VERIFICATION EMAIL for user@example.com
🔢 Verification Code: 1234
==================================================
```

### Option 2: Custom Email Service

Update `app/services/email_service.py` to use your preferred email service:

#### SendGrid Example:
```python
import sendgrid
from sendgrid.helpers.mail import Mail

# In _send_custom_verification_email method:
sg = sendgrid.SendGridAPIClient(api_key=settings.SENDGRID_API_KEY)
message = Mail(
    from_email='noreply@yourdomain.com',
    to_emails=email,
    subject='Your Verification Code',
    html_content=html_content
)
response = sg.send(message)
```

#### SMTP Example:
```python
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# In _send_custom_verification_email method:
msg = MIMEMultipart('alternative')
msg['Subject'] = 'Your Verification Code'
msg['From'] = settings.SMTP_FROM_EMAIL
msg['To'] = email
msg.attach(MIMEText(html_content, 'html'))

with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
    server.starttls()
    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
    server.send_message(msg)
```

## Frontend Integration

### 1. Signup Flow

```javascript
// Signup
const signup = async (userData) => {
  const response = await fetch('/auth/signup', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(userData)
  });
  
  if (response.ok) {
    // Show message: "Check your email for a 4-digit verification code"
    redirectToVerificationPage(userData.email);
  }
};
```

### 2. Email Verification Page

Create a page with a simple 4-digit code input:

```javascript
// Email verification page
const verifyEmail = async (email, verificationCode) => {
  if (!verificationCode || verificationCode.length !== 4) {
    showError('Please enter a valid 4-digit code');
    return;
  }
  
  const response = await fetch('/auth/verify-email', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ 
      email: email, 
      verification_code: verificationCode 
    })
  });
  
  if (response.ok) {
    showSuccess('Email verified! You can now log in.');
    redirectToLogin();
  } else {
    const error = await response.json();
    showError(error.detail);
  }
};

// HTML for verification form
const verificationForm = `
  <form id="verificationForm">
    <h2>Enter Verification Code</h2>
    <p>We sent a 4-digit code to your email address.</p>
    <input 
      type="text" 
      id="verificationCode" 
      placeholder="1234" 
      maxlength="4" 
      pattern="[0-9]{4}"
      style="font-size: 24px; text-align: center; letter-spacing: 8px;"
    />
    <button type="submit">Verify Email</button>
  </form>
`;
```

### 3. Resend Verification Code

```javascript
const resendVerificationCode = async (email) => {
  const response = await fetch('/auth/resend-verification', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email })
  });
  
  if (response.ok) {
    showSuccess('New verification code sent!');
  }
};
```

### 4. Login with Verification Check

```javascript
const login = async (credentials) => {
  const response = await fetch('/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(credentials)
  });
  
  if (response.status === 401) {
    const error = await response.json();
    if (error.detail.includes('Email not verified')) {
      showVerificationPrompt(credentials.email);
      return;
    }
  }
  
  if (response.ok) {
    const data = await response.json();
    storeAuthToken(data.access_token);
    redirectToDashboard();
  }
};
```

## Testing

### Manual Testing

1. **Signup**: Register a new user
2. **Check Logs**: Look for the 4-digit code in server logs (development mode)
3. **Verify**: Enter the 4-digit code in your app
4. **Login**: Attempt to login before and after verification

### Automated Testing

```python
# test_email_verification.py
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_signup_generates_verification_code():
    response = client.post("/auth/signup", json={
        "email": "test@example.com",
        "password": "testpassword",
        "full_name": "Test User"
    })
    assert response.status_code == 201
    assert "4-digit verification code" in response.json()["message"]

def test_login_requires_verification():
    # Signup first
    client.post("/auth/signup", json={
        "email": "test2@example.com",
        "password": "testpassword"
    })
    
    # Try to login without verification
    response = client.post("/auth/login", json={
        "email": "test2@example.com",
        "password": "testpassword"
    })
    assert response.status_code == 401
    assert "not verified" in response.json()["detail"].lower()

def test_verification_code_format():
    from app.services.auth_service import AuthService
    
    # Generate multiple codes and verify format
    for _ in range(10):
        code = AuthService.generate_verification_code()
        assert len(code) == 4
        assert code.isdigit()
        assert 1000 <= int(code) <= 9999
```

## Security Considerations

1. **Code Expiration**: Verification codes expire after 24 hours by default
2. **4-Digit Format**: Codes are always 4 digits (1000-9999)
3. **Single Use**: Codes are cleared after successful verification
4. **Rate Limiting**: Consider implementing rate limiting for resend requests
5. **Email Validation**: Email format is validated using Pydantic EmailStr

## Troubleshooting

### Common Issues

1. **Email not sending**: Check email service configuration and logs
2. **Code expired**: Users need to request a new verification code
3. **Invalid code**: Ensure code is exactly 4 digits and hasn't been used
4. **Database errors**: Verify schema changes were applied correctly

### Debug Mode

For development, verification codes are logged to console:
```
📧 VERIFICATION EMAIL for user@example.com
🔢 Verification Code: 1234
==================================================
```

## Email Template

The system sends beautiful HTML emails with the 4-digit code prominently displayed:

- **Large, styled verification code** (48px font size, colored, bordered)
- **Clear instructions** on how to use the code
- **Expiration notice** 
- **Professional design** with gradients and proper spacing

## Customization

### Code Generation

To change the code format, modify `AuthService.generate_verification_code()`:

```python
@staticmethod
def generate_verification_code() -> str:
    # For 6-digit codes:
    return str(random.randint(100000, 999999))
    
    # For alphanumeric codes:
    import string
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
```

### Email Templates

Customize the email template in `app/services/email_service.py`:

```python
html_content = f"""
<!-- Your custom HTML email template -->
<div style="text-align: center;">
    <h1>Your Code: {verification_code}</h1>
</div>
"""
```

### Verification Requirements

To make email verification optional:

```python
# In auth_service.py, comment out the verification check:
# if not user['is_email_verified']:
#     raise HTTPException(...)
```

### Code Expiration

Adjust code expiration in your `.env` file:
```env
EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS=1  # 1 hour instead of 24
```

## Production Deployment

1. **Email Service**: Configure a production email service (SendGrid, AWS SES, etc.)
2. **Environment Variables**: Set proper FRONTEND_URL for production
3. **SSL/TLS**: Ensure secure email delivery
4. **Monitoring**: Monitor email delivery rates and code usage
5. **Rate Limiting**: Implement rate limiting for code requests

## Support

If you encounter issues:
1. Check the server logs for verification codes (development)
2. Verify database schema is properly set up
3. Confirm environment variables are correctly configured
4. Test email service connectivity separately
5. Ensure codes are exactly 4 digits and haven't expired 