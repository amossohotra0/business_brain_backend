from typing import Dict, Any
from app.core.config import settings
from app.db.supabase_client import supabase
import logging
from typing import Optional

try:
    # Optional import; only used if configured
    import sendgrid
    from sendgrid.helpers.mail import Mail, Email, Content
except Exception:
    sendgrid = None

logger = logging.getLogger(__name__)

class EmailService:
    
    @staticmethod
    async def send_verification_email(email: str, verification_code: str, user_name: str = None) -> bool:
        """
        Send email verification with 4-digit code.
        
        Args:
            email: User's email address
            verification_code: 4-digit verification code
            user_name: User's name for personalization
            
        Returns:
            bool: True if email sent successfully, False otherwise
        """
        try:
            # For development/testing - log the verification code
            logger.info(f"Verification code for {email}: {verification_code}")
            # Config diagnostics
            logger.info(
                "Email config: has_api_key=%s, sender_email=%s, sender_name=%s, sendgrid_loaded=%s",
                bool(settings.SENDGRID_API_KEY), settings.SENDER_EMAIL, settings.SENDER_NAME, sendgrid is not None
            )
            
            # Method 1: Using Supabase Auth with custom template (if configured)
            try:
                # Note: Supabase doesn't directly support custom verification emails
                # This is a fallback that logs the code for development
                logger.info(f"Would send verification code {verification_code} to {email}")
                
                # In production, you should use a proper email service
                return await EmailService._send_custom_verification_email(email, verification_code, user_name)
                
            except Exception as supabase_error:
                logger.warning(f"Supabase email failed: {supabase_error}")
                
                # Fallback to custom email service
                return await EmailService._send_custom_verification_email(email, verification_code, user_name)
                
        except Exception as e:
            logger.error(f"Failed to send verification email to {email}: {str(e)}")
            return False
    
    @staticmethod
    async def _send_custom_verification_email(email: str, verification_code: str, user_name: str = None) -> bool:
        """
        Custom email sending method for 4-digit verification codes.
        
        Options:
        - SendGrid
        - AWS SES
        - Mailgun
        - SMTP
        - Resend
        """
        try:
            subject = "Your Verification Code"
            
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <title>Email Verification</title>
                <style>
                    body {{ 
                        font-family: Arial, sans-serif; 
                        line-height: 1.6; 
                        color: #333; 
                        background-color: #f4f4f4;
                        margin: 0;
                        padding: 20px;
                    }}
                    .container {{ 
                        max-width: 600px; 
                        margin: 0 auto; 
                        background-color: white;
                        border-radius: 10px;
                        overflow: hidden;
                        box-shadow: 0 0 20px rgba(0,0,0,0.1);
                    }}
                    .header {{ 
                        background: linear-gradient(135deg, #007bff, #0056b3);
                        color: white; 
                        padding: 30px 20px; 
                        text-align: center; 
                    }}
                    .content {{ 
                        padding: 40px 30px; 
                        text-align: center;
                    }}
                    .verification-code {{ 
                        font-size: 48px; 
                        font-weight: bold; 
                        color: #007bff; 
                        background-color: #f8f9fa;
                        padding: 20px;
                        border-radius: 10px;
                        letter-spacing: 8px;
                        margin: 30px 0;
                        border: 2px dashed #007bff;
                    }}
                    .instructions {{
                        background-color: #e3f2fd;
                        padding: 20px;
                        border-radius: 8px;
                        margin: 20px 0;
                    }}
                    .footer {{ 
                        padding: 20px; 
                        text-align: center; 
                        color: #666; 
                        font-size: 14px;
                        background-color: #f8f9fa;
                    }}
                    .warning {{
                        color: #e74c3c;
                        font-size: 14px;
                        margin-top: 20px;
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h1>📧 Email Verification</h1>
                        <p>Welcome to Business Brain!</p>
                    </div>
                    <div class="content">
                        <h2>Hi{f" {user_name}" if user_name else ""}! 👋</h2>
                        <p>Thank you for signing up! Please use the verification code below to complete your registration:</p>
                        
                        <div class="verification-code">
                            {verification_code}
                        </div>
                        
                        <div class="instructions">
                            <h3>📝 How to verify:</h3>
                            <p>1. Go back to the app</p>
                            <p>2. Enter this 4-digit code</p>
                            <p>3. Complete your registration</p>
                        </div>
                        
                        <p>This verification code will expire in <strong>{settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS} hours</strong>.</p>
                        
                        <div class="warning">
                            <p>⚠️ If you didn't create an account with us, please ignore this email.</p>
                        </div>
                    </div>
                    <div class="footer">
                        <p>© 2024 Business Brain. All rights reserved.</p>
                        <p>This is an automated message, please do not reply.</p>
                    </div>
                </div>
            </body>
            </html>
            """
            
            # Prefer SendGrid if configured
            if settings.SENDGRID_API_KEY and settings.SENDER_EMAIL and sendgrid is not None:
                try:
                    sg = sendgrid.SendGridAPIClient(api_key=settings.SENDGRID_API_KEY)
                    from_email = Email(settings.SENDER_EMAIL, settings.SENDER_NAME)
                    message = Mail(from_email=from_email, to_emails=email, subject=subject, html_content=html_content)
                    response = sg.send(message)
                    status = getattr(response, 'status_code', None)
                    body = getattr(response, 'body', None)
                    logger.info(f"SendGrid verification email result -> to={email}, status=%s, body=%s", status, body)
                    return bool(status) and 200 <= status < 300
                except Exception as sg_error:
                    logger.error(f"SendGrid error sending verification email to {email}: {sg_error}")
                    # fallthrough to logging
            elif settings.SENDGRID_API_KEY and settings.SENDER_EMAIL and sendgrid is None:
                logger.error("SendGrid configured but package not loaded. Ensure 'sendgrid' is installed.")
            
            # Fallback: just log in development
            logger.info(f"📧 DEV VERIFICATION EMAIL for {email}")
            logger.info(f"Subject: {subject}")
            logger.info(f"🔢 Verification Code: {verification_code}")
            logger.info("=" * 50)
            
            # AWS SES:
            # import boto3
            # ses = boto3.client('ses', region_name=settings.AWS_REGION)
            # response = ses.send_email(Source='noreply@yourdomain.com', Destination={'ToAddresses': [email]}, Message={'Subject': {'Data': subject}, 'Body': {'Html': {'Data': html_content}}})
            
            # SMTP:
            # import smtplib
            # from email.mime.multipart import MIMEMultipart
            # from email.mime.text import MIMEText
            # msg = MIMEMultipart('alternative')
            # msg['Subject'] = subject
            # msg['From'] = settings.SMTP_FROM_EMAIL
            # msg['To'] = email
            # msg.attach(MIMEText(html_content, 'html'))
            # with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            #     server.starttls()
            #     server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            #     server.send_message(msg)
            
            return True
            
        except Exception as e:
            logger.error(f"Custom email sending failed: {str(e)}")
            return False
    
    @staticmethod
    async def send_password_reset_email(email: str, reset_token: str, user_name: str = None) -> bool:
        """Send password reset email."""
        try:
            reset_url = f"{settings.FRONTEND_URL}/reset-password?token={reset_token}&email={email}"
            
            # Using Supabase's built-in password reset
            response = supabase.auth.reset_password_email(email, {
                "redirectTo": reset_url
            })
            
            logger.info(f"Password reset email sent to {email}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send password reset email to {email}: {str(e)}")
            return False
    
    @staticmethod
    async def send_welcome_email(email: str, user_name: str = None) -> bool:
        """Send welcome email after successful verification."""
        try:
            logger.info(f"🎉 Welcome email for {email} - Email verified successfully!")
            logger.info(
                "Email config: has_api_key=%s, sender_email=%s, sender_name=%s, sendgrid_loaded=%s",
                bool(settings.SENDGRID_API_KEY), settings.SENDER_EMAIL, settings.SENDER_NAME, sendgrid is not None
            )
            
            subject = "Welcome to Business Brain! 🎉"
            
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <title>Welcome!</title>
                <style>
                    body {{ 
                        font-family: Arial, sans-serif; 
                        line-height: 1.6; 
                        color: #333; 
                        background-color: #f4f4f4;
                        margin: 0;
                        padding: 20px;
                    }}
                    .container {{ 
                        max-width: 600px; 
                        margin: 0 auto; 
                        background-color: white;
                        border-radius: 10px;
                        overflow: hidden;
                        box-shadow: 0 0 20px rgba(0,0,0,0.1);
                    }}
                    .header {{ 
                        background: linear-gradient(135deg, #28a745, #20c997);
                        color: white; 
                        padding: 30px 20px; 
                        text-align: center; 
                    }}
                    .content {{ 
                        padding: 40px 30px; 
                        text-align: center;
                    }}
                    .success-icon {{
                        font-size: 64px;
                        margin: 20px 0;
                    }}
                    .footer {{ 
                        padding: 20px; 
                        text-align: center; 
                        color: #666; 
                        font-size: 14px;
                        background-color: #f8f9fa;
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h1>🎉 Welcome!</h1>
                        <p>Your email has been verified successfully</p>
                    </div>
                    <div class="content">
                        <div class="success-icon">✅</div>
                        <h2>Hi{f" {user_name}" if user_name else ""}!</h2>
                        <p>Congratulations! Your email has been verified and your account is now active.</p>
                        <p>You can now enjoy all the features of Business Brain.</p>
                        <p>Thank you for joining us! 🚀</p>
                    </div>
                    <div class="footer">
                        <p>© 2024 Business Brain. All rights reserved.</p>
                    </div>
                </div>
            </body>
            </html>
            """
            
            # Prefer SendGrid if configured
            if settings.SENDGRID_API_KEY and settings.SENDER_EMAIL and sendgrid is not None:
                try:
                    sg = sendgrid.SendGridAPIClient(api_key=settings.SENDGRID_API_KEY)
                    from_email = Email(settings.SENDER_EMAIL, settings.SENDER_NAME)
                    message = Mail(from_email=from_email, to_emails=email, subject=subject, html_content=html_content)
                    response = sg.send(message)
                    status = getattr(response, 'status_code', None)
                    body = getattr(response, 'body', None)
                    logger.info(f"SendGrid welcome email result -> to={email}, status=%s, body=%s", status, body)
                    return bool(status) and 200 <= status < 300
                except Exception as sg_error:
                    logger.error(f"SendGrid error sending welcome email to {email}: {sg_error}")
                    # fallthrough to logging
            elif settings.SENDGRID_API_KEY and settings.SENDER_EMAIL and sendgrid is None:
                logger.error("SendGrid configured but package not loaded. Ensure 'sendgrid' is installed.")

            # Fallback: log in development
            logger.info(f"📧 DEV WELCOME EMAIL for {email}")
            logger.info(f"Subject: {subject}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send welcome email to {email}: {str(e)}")
            return False 