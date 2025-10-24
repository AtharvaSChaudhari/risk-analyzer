# LoanRisk.ai (Django)

A Django web app that fetches 180-day bank transactions CSV from Supabase, analyzes spending/behavior to produce a risk score (0-100), loan eligibility, and key metrics (monthly spend, savings, total savings, breakdowns). Results are available via JSON API and an animated dashboard UI.

## Features
- **Supabase integration**: Looks up CSV URL in `bank_accounts` table by `bank_name`, `account_number`, `ifsc_code`.
- **ML/analytics**: Parses CSV (date, description, amount, type, category, UPI App), computes:
  - Risk score (0-100) + eligibility flag + reasons
  - Monthly spend, credit, savings, total savings
  - UPI app and category breakdowns
  - Volatility, saving rate, net cash flow
- **API**:
  - `POST /api/analyze/` with bank details + income
  - `GET /api/analyze/latest/` for the logged-in user's linked bank
- **Animated dashboard**: Chart.js + TailwindCSS via CDN.
- **Auth flow**: Register (name, email, password, phone, income, gig platforms, family members) → Add bank → Dashboard.

## Requirements
- Python 3.10+
- Supabase project with table `bank_accounts (id, bank_name, account_number, ifsc_code, csv_data_links)` and accessible via URL/key.

## Setup (Windows PowerShell)
1. Create and activate a venv
```
python -m venv .venv
.\.venv\Scripts\Activate
```
2. Install deps
```
pip install -r requirements.txt
```
3. Configure environment
- Copy `.env.example` to `.env`
- Fill `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `DJANGO_SECRET_KEY`

4. Initialize DB
```
python manage.py makemigrations
python manage.py migrate
```
5. Run dev server
```
python manage.py runserver
```

Open http://127.0.0.1:8000/ → Register → Add bank → Dashboard

## API Usage
- POST analyze by bank details
```
curl -X POST http://127.0.0.1:8000/api/analyze/ \
  -H "Content-Type: application/json" \
  -d '{
    "bank_name": "HDFC Bank",
    "account_number": "1234567890",
    "ifsc_code": "HDFC0001234",
    "monthly_income": 60000
  }'
```
- GET analyze latest (requires login cookie)
```
curl http://127.0.0.1:8000/api/analyze/latest/
```

## CSV Format Expectations
- Headers (case-insensitive): `date, description, amount, type, category, UPI App`
- `type` values should indicate debit/credit (e.g., "debit"/"credit").

## Notes
- Risk scoring is heuristic for demo purposes; adjust weighting in `core/services/scoring.py`.
- Ensure Supabase RLS and permissions allow the `select` query for `bank_accounts`.
