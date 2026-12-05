import os, smtplib
from email.message import EmailMessage
from dotenv import load_dotenv
load_dotenv()
def send_verification_email(to,code):
    host=os.getenv("SMTP_HOST"); user=os.getenv("SMTP_USER"); password=os.getenv("SMTP_PASSWORD")
    if not all([host,user,password]): return False
    msg=EmailMessage(); msg["Subject"]="Fraximus Journal email verification"; msg["From"]=os.getenv("SMTP_FROM",user); msg["To"]=to
    msg.set_content(f"Your Fraximus Secure Journal verification code is {code}. It expires in 15 minutes.")
    try:
        with smtplib.SMTP(host,int(os.getenv("SMTP_PORT","587")),timeout=15) as s:
            s.starttls(); s.login(user,password); s.send_message(msg)
        return True
    except Exception: return False
