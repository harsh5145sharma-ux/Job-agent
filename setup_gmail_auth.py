"""
Run this script ONCE on your local computer to authorize Gmail API
and generate token.json (plus print values for GitHub Actions Secrets).
"""
import json
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/gmail.compose"]

def main():
    flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
    creds = flow.run_local_server(port=0)

    with open("token.json", "w", encoding="utf-8") as token:
        token.write(creds.to_json())

    data = json.loads(creds.to_json())
    print("\n=== SUCCESS! token.json saved ===")
    print("Add these 3 values as GitHub Repository Secrets:")
    print(f"GMAIL_CLIENT_ID     = {data.get('client_id')}")
    print(f"GMAIL_CLIENT_SECRET = {data.get('client_secret')}")
    print(f"GMAIL_REFRESH_TOKEN = {data.get('refresh_token')}")
    print("\nDo NOT commit credentials.json or token.json to GitHub!")

if __name__ == "__main__":
    main()
