import email.utils
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import os
import random
import smtplib
import time
import pandas as pd

# --- CONFIGURATION ---
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "YOUR EMAIL"
# *Go to Google Account Settings (myaccount.google.com).

# Navigate to the Security tab.

# Enable 2-Step Verification (this is mandatory to see the app password option).

# Search for "App passwords" in the top search bar.

# Create a new app password (give it a name like Python Core Engine), copy the generated 16-letter code, and paste it into the script's password field.

SENDER_PASSWORD = "Your Password here"
CSV_FILE = "recipient.csv"                  
RESUME_FILENAME = "Sidhu_Mehtab_Singh_CV.pdf" 


def load_template(filename="template-2.txt"):
    with open(filename, "r", encoding="utf-8") as f:
        return f.read()


def send_emails():
    raw_template = load_template()

    if not os.path.exists(RESUME_FILENAME):
        print(f"❌ Error: Missing file '{RESUME_FILENAME}' in your current folder.")
        return
    
    print(f"📄 Resume file detected: {RESUME_FILENAME}.")

    try:
        df = pd.read_csv(CSV_FILE)
        
        # --- SELF-HEALING STATUS RESET ---
        if "Status" not in df.columns:
            df["Status"] = "Pending"
        else:
            df["Status"] = df["Status"].fillna("Pending").str.strip()
            # Also reset these new connection-failed rows back to Pending automatically
            error_mask = df["Status"].str.contains("Failed", case=False, na=False)
            if error_mask.any():
                print(f"🔄 Auto-resetting {error_mask.sum()} failed rows back to 'Pending' for this run...")
                df.loc[error_mask, "Status"] = "Pending"
                df.to_csv(CSV_FILE, index=False)
                
    except Exception as e:
        print(f"❌ Failed to parse CSV database file: {e}")
        return

    pending_rows = df[df["Status"] == "Pending"]
    if pending_rows.empty:
        print("🎉 Complete! No pending targets found in queue.")
        return

    print(f"📈 Processing queue. Total pending profiles: {len(pending_rows)}\n")

    for index, row in df.iterrows():
        if row["Status"] != "Pending":
            continue

        recipient_email = str(row["Email"]).strip()
        recipient_name = str(row["Name"]).strip()
        company_name = str(row["Company"]).strip()
        personalization_text = str(row["Personalization"]).strip()
        target_role = str(row["Role"]).strip() if "Role" in df.columns else "Research Intern"

        print(f"🚀 Compiling pitch for {recipient_name} ({company_name})...")

        try:
            # Build formatting arguments
            format_args = {
                "Name": recipient_name,
                "Company": company_name,
                "Personalization": personalization_text,
                "Role": target_role
            }

            # Render text template
            try:
                full_email_text = raw_template.format(**format_args).strip()
            except KeyError as form_err:
                print(f"❌ Template Error: template.txt requested key {form_err} which is missing from CSV.")
                df.at[index, "Status"] = f"Failed (Template Key Mismatch: {form_err})"
                df.to_csv(CSV_FILE, index=False)
                continue

            # Fail-safe subject/body layout extraction
            if "\n" in full_email_text:
                subject_line, email_body = full_email_text.split("\n", 1)
                subject_line = subject_line.strip()
                email_body = email_body.strip()
            else:
                subject_line = f"[Inquiry] Opportunities at {company_name}"
                email_body = full_email_text

            if not subject_line or not email_body:
                print(f"❌ Content Processing Error: Rendered text layout separation failed.")
                df.at[index, "Status"] = "Failed (Empty Fields)"
                df.to_csv(CSV_FILE, index=False)
                continue

            # Build MIME structural infrastructure
            msg = MIMEMultipart()
            msg["From"] = SENDER_EMAIL
            msg["To"] = recipient_email
            msg["Subject"] = subject_line
            msg["Date"] = email.utils.formatdate(localtime=True)
            
            msg.attach(MIMEText(email_body, "plain"))

            # Attach PDF CV
            with open(RESUME_FILENAME, "rb") as f:
                attachment = MIMEApplication(f.read(), _subtype="pdf")
                attachment.add_header(
                    "Content-Disposition", 
                    "attachment", 
                    filename=os.path.basename(RESUME_FILENAME)
                )
                msg.attach(attachment)

            # --- DYNAMIC CONNECTION LIFE-CYCLE ---
            # Connect, authenticate, send, and close immediately for *this single email*
            print(f"🔌 Opening secure connection for {recipient_email}...")
            server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=15)
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            
            server.sendmail(SENDER_EMAIL, recipient_email, msg.as_string())
            server.quit()  # Terminate connection safely cleanly
            
            print(f"✅ Transmitted successfully to: {recipient_email}")
            df.at[index, "Status"] = "Sent"

        except Exception as e:
            print(f"❌ Transmission pipeline dropped for user {recipient_email}: {e}")
            df.at[index, "Status"] = f"Failed ({type(e).__name__})"

        finally:
            # Save progress incrementally to disk
            df.to_csv(CSV_FILE, index=False)

        # Anti-spam safety buffer delay interval
        delay = random.randint(30, 60)
        print(f"⏳ Sleeping for {delay} seconds before next fresh handshake...\n")
        time.sleep(delay)

    print("🏁 Sequence complete.")


if __name__ == "__main__":
    send_emails()