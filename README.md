# NoteCraft AI — PaperFlow Studio

Streamlit study-notes application with Groq Cloud / local Ollama, YouTube transcript input, multilingual notes, notebook preview, Markdown tables, editing and TXT/PDF export. Includes a separate FastAPI + Razorpay payment service.

## Run locally (preview mode)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m streamlit run app.py
```

Open http://localhost:8501. Add `.streamlit/secrets.toml` with `GROQ_API_KEY = "..."` for Groq. Never commit secrets.

## Groq DNS/network troubleshooting

The app now distinguishes DNS lookup failures from invalid API keys. If it reports DNS failure, run `nslookup api.groq.com` and `Test-NetConnection api.groq.com -Port 443`. Test another network/hotspot, flush the Windows DNS cache with `ipconfig /flushdns`, and check VPN/proxy/firewall settings. Application code cannot repair a DNS resolver or ISP outage.

## Razorpay integration — test mode first

The payment backend creates a fixed ₹10 (1000 paise) server-side order, hosts Razorpay Standard Checkout, verifies the checkout signature on the server, fetches the payment and only marks an order paid when Razorpay reports it as captured. The Streamlit frontend checks the backend order status before unlocking one notebook generation.

1. Create a Razorpay account and generate **Test Mode** API keys.
2. Run the payment backend in a second PowerShell terminal from this project folder:

```powershell
$env:RAZORPAY_KEY_ID = "rzp_test_..."
$env:RAZORPAY_KEY_SECRET = "..."
$env:FRONTEND_URL = "http://localhost:8501"
$env:PAYMENT_DB_PATH = ".\data\payments.db"
uvicorn payment_service:app --reload --port 8000
```

3. Create `.streamlit/secrets.toml` (merge with your existing Groq key):

```toml
GROQ_API_KEY = "your_groq_key"
PAYMENT_API_URL = "http://localhost:8000"
PAYMENTS_ENABLED = "true"
```

4. Start Streamlit in the first terminal. Test checkout using Razorpay test mode only. Never use live keys during development.

## Deployment

Recommended split deployment:

- **Frontend:** Streamlit Community Cloud. Select the repository and app entry point `app.py`. Add `GROQ_API_KEY`, `PAYMENT_API_URL` and `PAYMENTS_ENABLED = "true"` in app Secrets.
- **Payment backend:** Deploy `render.yaml` on Render. Add `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and `FRONTEND_URL` in Render environment variables. Keep the persistent disk mounted at `/var/data`; SQLite payment records must survive restarts.
- Set `PAYMENT_API_URL` to the deployed backend HTTPS URL. Add your final frontend URL and required policy pages to Razorpay website/app details.

For production scale, replace SQLite with managed PostgreSQL and add rate limiting, authenticated user accounts, webhook reconciliation, monitoring, and a documented refund/support workflow. This starter payment ledger is not yet a complete multi-user SaaS entitlement system.

## Security notes

- Razorpay secret and Groq API key stay server-side in environment variables / Streamlit Secrets. Never put them in HTML, GitHub, or screenshots.
- Order amount is fixed server-side; the browser cannot choose the amount.
- Payment success requires server-side signature verification and a captured payment record.
- The app uses a one-time session credit. This is suitable for a controlled prototype, not yet durable entitlements across devices/sessions.

## Important limitations

- Groq requires working DNS and outbound HTTPS. A Python app cannot fix a broken local resolver, ISP issue, firewall or proxy.
- Public cloud cannot access Ollama running on your personal computer at `localhost`. Use Groq or a hosted model endpoint for cloud users.
- YouTube captions can be unavailable or blocked; paste transcript remains the fallback.
- Do not switch to Live payments until test checkout, signature verification, captured status, refund handling, privacy/terms/contact pages, and Razorpay activation are complete.
