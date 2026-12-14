# SmartCart – Full-Stack eCommerce Application

Flask and MySQL shopping application with separate admin and customer interfaces, product management, cart, shipping address, Razorpay test checkout and optional email confirmation.

## Local setup (Windows PowerShell)

1. Install Python 3.10+ and MySQL Server. Open the project folder in VS Code.
2. Run `python -m venv .venv`, then `.venv\Scripts\Activate.ps1` and `pip install -r requirements.txt`.
3. Execute `ecommerce db.sql` in MySQL Workbench on a fresh database. Existing schemas may require migration; back up existing data first.
4. Run `Copy-Item .env.example .env`. Set database credentials, a strong admin password (username defaults to eshwar) and a random secret (generate with `python -c "import secrets; print(secrets.token_hex(32))"`). Set your own Razorpay test keys for checkout and optional SMTP credentials for email.
5. Run `python buy.py` and open http://127.0.0.1:5000.
6. Sign in as admin and add products with images. Register a new customer account to shop.

## Verification and limitations

Python syntax checked. MySQL, browser workflows, payment and email require local integration testing. This is a portfolio/demo application, not production-ready. Inventory reservation, comprehensive input validation, CSRF protection and payment reconciliation need further work before production use. Do not use live payment credentials. Existing plaintext customer passwords are not migrated; use fresh accounts. Rotate any credentials previously embedded in the original project. Never commit `.env`.

For an existing user_data table, run DESCRIBE user_data; the application expects a pin VARCHAR(255) column. Back up and migrate older schemas before use.
