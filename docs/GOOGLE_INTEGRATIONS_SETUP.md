# Google Workspace Integration Setup Guide (PlacementOps)

PlacementOps separates external integrations into two explicit modes:

1. **TEST_MODE (default):** Uses controlled mock adapters for development and automated tests. All responses explicitly report `mode="test_mode"` and `simulated=True`.
2. **LIVE_DEMO_MODE:** Uses authorized Google OAuth credentials and enforces `LIVE_RECIPIENT_ALLOWLIST` before any outbound email is sent.

## 1. Google Cloud Console Setup
1. Open the Google Cloud Console and create/select a project (e.g., `PlacementOps-Hackathon`).
2. Enable the minimum required APIs:
   - **Gmail API**
   - **Google Sheets API**
   - **Google Calendar API**

## 2. OAuth Consent Screen & Minimum Scopes
1. Navigate to **APIs & Services -> OAuth consent screen**.
2. Choose **External** (Testing mode) and add your authorized placement officer & test accounts under **Test users**.
3. Configure **only** the minimum required scopes:
   - `https://www.googleapis.com/auth/gmail.readonly`
   - `https://www.googleapis.com/auth/gmail.send`
   - `https://www.googleapis.com/auth/spreadsheets`
   - `https://www.googleapis.com/auth/calendar.events`

## 3. OAuth Client & Local Token Storage
1. Create an **OAuth 2.0 Client ID** (Desktop App).
2. Download the client secret JSON **outside** the repository (or into an ignored path) and run your OAuth consent flow to save an authorized token JSON file (containing `token`, `refresh_token`, `client_id`, `client_secret`, `scopes`).
3. **NEVER commit** `credentials*.json`, `token*.json`, `.env`, or any secrets to Git.

## 4. Environment Configuration (`.env`)
```env
INTEGRATION_MODE=LIVE_DEMO_MODE
GOOGLE_OAUTH_TOKEN_FILE=C:/path/to/secure/google_oauth_token.json
GOOGLE_SHEETS_SPREADSHEET_ID=your_test_spreadsheet_id
GOOGLE_CALENDAR_ID=primary
LIVE_RECIPIENT_ALLOWLIST=officer-test@example.com,demo-inbox@example.com
EMAIL_DRY_RUN=false
```

## 5. Safety Guarantees
- Outbound emails in `LIVE_DEMO_MODE` are **blocked** unless:
  1. `GOOGLE_OAUTH_TOKEN_FILE` exists and is valid,
  2. Every recipient is listed in `LIVE_RECIPIENT_ALLOWLIST`, and
  3. A valid, non-expired, payload-bound `ApprovalRequest` is `approved` by a `placement_officer`.
