# FinoBot

<div align="center">

## Need a Custom Telegram Bot?

**I build Telegram bots tailored to your needs.**

### Contact me on Telegram: [@IliaAzad](https://t.me/IliaAzad)

</div>

A Persian-language Telegram shop bot built with Python. FinoBot provides a simple storefront for Telegram Premium, Stars, Gifts, VPN packages, and local-network configurations, with an admin workflow for reviewing orders and supporting customers.

> This repository contains the bot source code in `finobot-github/`. Configure your own Telegram bot and payment details before running it.

## Screenshots

![FinoBot screenshot](./Screenshot%202027-01-01%20142823.png)

## Features

- Live USDT-to-rial pricing from the Nobitex market API, with configurable rounding.
- Product selection and order submission for Telegram Premium, Stars, Gifts, VPN, and local-network configurations.
- Receipt upload (images or PDF up to 10 MB) and admin approval/rejection workflow.
- Customer-facing order tracking codes.
- Duplicate order-status transitions are guarded against repeated admin clicks.
- Admin dashboard with sales statistics, pending orders, order history, users, and blocked users.
- Customer support chat between users and the admin.
- Order history and remaining subscription days.
- Required Telegram channel membership check.
- SQLite storage with automatic startup backups (latest 10 backups retained).
- Rotating application logs in `finobot-github/finobot.log`.

## Tech stack

- Python
- [python-telegram-bot](https://python-telegram-bot.org/)
- [httpx](https://www.python-httpx.org/)
- [python-dotenv](https://pypi.org/project/python-dotenv/)
- SQLite
- Linux / systemd (deployment)

## Repository structure

```text
.
├── README.md
├── .env.example
├── .gitignore
├── Screenshot 2027-01-01 142823.png
└── finobot-github/
    ├── bot.py
    ├── requirements.txt
    └── README.md
```

## Requirements

- Python 3.10 or newer
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- A Telegram channel for the membership check
- Admin Telegram numeric user ID

## Setup

1. Clone the repository:

   ```bash
   git clone https://github.com/iliaazad223344-cyber/finobot.git
   cd finobot
   ```

2. Create and activate a virtual environment:

   **Linux / macOS**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   **Windows PowerShell**
   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```bash
   pip install -r finobot-github/requirements.txt
   ```

4. Create your environment file:

   **Linux / macOS**
   ```bash
   cp .env.example .env
   ```

   **Windows PowerShell**
   ```powershell
   Copy-Item .env.example .env
   ```

5. Edit `.env` and enter your own values. `CARD_NUMBER` must contain 16 digits. Never commit your real `.env` file. The bot looks for `.env` in the script folder first, then in the repository root.

6. Run the bot from the repository root:

   ```bash
   python finobot-github/bot.py
   ```

## Environment variables

| Variable | Required | Description |
| --- | --- | --- |
| `BOT_TOKEN` | Yes | Telegram bot token from BotFather |
| `ADMIN_ID` | Yes | Numeric Telegram user ID of the admin |
| `CARD_NUMBER` | Yes | 16-digit payment card number displayed by the bot |
| `CARD_OWNER` | Yes | Payment card holder name |
| `CHANNEL` | Yes | Channel username or ID used for membership checks |
| `CHANNEL_URL` | Yes | Public or invite URL shown in the join button |

The bot must be an administrator of the required channel so it can check membership.

## Data and security

- The SQLite database is created locally as `finobot-github/finobot.db` when the bot starts.
- Keep `.env`, database files, the `backups/` directory, logs, and Python cache files out of version control.
- Before opening or migrating an existing database, the bot creates a consistent SQLite backup and keeps the 10 newest backup files in `finobot-github/backups/`. These backups contain customer and order data; keep them private and copy them off the server periodically.
- Do not share your bot token, payment credentials, or customer data.
- Verify every payment manually against your bank account; a receipt image alone is not proof of payment.

## Notes

- Prices, product availability, and fulfillment are configured in `finobot-github/bot.py`.
- The bot uses the Nobitex API to retrieve the current USDT price. Network/API failures are handled with a user-facing retry message and written to the rotating log.
- Startup stops with a clear configuration message if required credentials are missing or malformed.
- This project is provided as a code sample. Review and test it in your own environment before using it for real transactions.

## Custom Telegram Bot Development\n\nNeed a Telegram bot for your business, shop, or project? I build custom Telegram bots tailored to your requirements.\n\n**Contact me on Telegram: [@IliaAzad](https://t.me/IliaAzad)**\n\n## License

No license has been specified yet. All rights are reserved by the repository owner unless a license is added.
