import pandas as pd
import os
import webbrowser
import tempfile
import smtplib
from configparser import ConfigParser
from jinja2 import Environment, FileSystemLoader
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import getpass
from datetime import datetime

# ----------------------------------------------------
# Load CONFIG
# ----------------------------------------------------
config = ConfigParser()
config.read("config.ini")

SMTP_SERVER = config["SMTP"]["server"]
SMTP_PORT = config["SMTP"].getint("port")

USERNAME = input("Enter SMTP email (your account): ").strip()
PASSWORD = getpass.getpass("Enter SMTP password or app password: ")

TEMPLATE_FOLDER = config["PATHS"]["templates_folder"]
ATTACH_FOLDER = config["PATHS"]["attachments_folder"]
DEFAULT_TEMPLATE = config["TEMPLATES"]["default"]

# ----------------------------------------------------
# Setup Jinja2 Template
# ----------------------------------------------------
env = Environment(loader=FileSystemLoader(TEMPLATE_FOLDER))
template = env.get_template(DEFAULT_TEMPLATE)

# ----------------------------------------------------
# GLOBAL LOG LIST
# ----------------------------------------------------
log_entries = []


# ----------------------------------------------------
# Email Sending with Retry
# ----------------------------------------------------
def send_email(to_email, subject, html_body, attachment_path=None):

    msg = MIMEMultipart()
    msg["From"] = USERNAME
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(html_body, "html"))

    if attachment_path and os.path.exists(attachment_path):
        with open(attachment_path, "rb") as f:
            part = MIMEApplication(f.read(), _subtype="pdf")
            part.add_header(
                "Content-Disposition",
                "attachment",
                filename=os.path.basename(attachment_path)
            )
            msg.attach(part)

    # ===== Retry Logic (3 attempts) =====
    for attempt in range(1, 4):
        try:
            with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
                server.starttls()
                server.login(USERNAME, PASSWORD)
                server.send_message(msg)

            print(f"✔ Email Sent to {to_email}")
            return True  # success

        except Exception as e:
            print(f"❌ Attempt {attempt} Failed for {to_email} → {e}")

            if attempt == 3:
                return str(e)  # return error message after final try


# ----------------------------------------------------
# Preview in Browser
# ----------------------------------------------------
def show_preview(html_data):
    temp = tempfile.NamedTemporaryFile(delete=False, suffix=".html")
    temp.write(html_data.encode("utf-8"))
    temp.close()
    webbrowser.open(f"file://{temp.name}")


# ----------------------------------------------------
# MAIN
# ----------------------------------------------------
def main():
    df = pd.read_csv("employees.csv")

    emp_code_input = input("Enter employee code (comma-separated) or ALL: ").strip()
    Pay_Month = input("Enter PayPeriod (Example: Nov-2025): ").strip()

    if emp_code_input.lower() == "all":
        df_selected = df
    else:
        codes = [code.strip() for code in emp_code_input.split(",")]
        df_selected = df[df["EmployeeCode"].astype(str).isin(codes)]

    if df_selected.empty:
        print("No employee found for given code(s).")
        return

    first_preview_done = False

    for _, row in df_selected.iterrows():

        html = template.render(
            PayPeriod=Pay_Month,
            EmployeeName=row["EmployeeName"]
        )

        attachment_path = os.path.join(ATTACH_FOLDER, row["Payslip"])

        # Show preview only for the FIRST email
        if not first_preview_done:
            show_preview(html)
            print("Opening preview in browser...")
            first_preview_done = True

        print("\n-----------------------------------------")
        print(f"Recipient     : {row['Email']}")
        print(f"Employee      : {row['EmployeeName']}")
        print(f"Employee Code : {row['EmployeeCode']}")
        print(f"Payslip File  : {row['Payslip']}")
        print(f"Month         : {Pay_Month}")
        print("-----------------------------------------")

        action = input("Send? (y = yes, n = skip, c = cancel): ").lower().strip()

        if action == "c":
            print("❌ Cancelled all remaining emails.")
            break

        elif action == "n":
            print("⏩ Skipped.\n")
            log_entries.append([
                row["EmployeeCode"], row["Email"], "SKIPPED", "-", str(datetime.now())
            ])
            continue

        elif action == "y":
            result = send_email(row["Email"], f"Payslip – {Pay_Month}", html, attachment_path)

            if result is True:
                log_entries.append([
                    row["EmployeeCode"], row["Email"], "SUCCESS", "-", str(datetime.now())
                ])
            else:
                log_entries.append([
                    row["EmployeeCode"], row["Email"], "FAILED", result, str(datetime.now())
                ])
                print("❌ Failed. Moving to next employee...\n")

        else:
            print("Invalid choice. Skipping.")
            log_entries.append([
                row["EmployeeCode"], row["Email"], "INVALID INPUT SKIPPED", "-", str(datetime.now())
            ])

    # ===== Write Log File =====
    # Create log folder name
    log_folder = "logs"

    # Create folder if not exists
    os.makedirs(log_folder, exist_ok=True)

    # Final log file path
    log_file_path = os.path.join(log_folder, f"log_{Pay_Month}.csv")
    df_log = pd.DataFrame(log_entries,
                          columns=["EmployeeCode", "Email", "Status", "Error", "Timestamp"])
    df_log.to_csv(log_file_path, index=False, encoding="utf-8")

    print(f"\n📄 Log file saved → {log_file_path}\n")
    print("📨 Mail Merge Completed.\n")


if __name__ == "__main__":
    main()
