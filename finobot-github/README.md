# FinoBot

A Persian-language Telegram shop bot written in Python. I built it while learning Python, with the help of AI tools, and deployed it on a Linux VPS.

## Features
- Live USDT price from the Nobitex API, with configurable rounding
- Order flow: choose a product, pay by card, upload the receipt
- Admin panel: approve, reject with a reason, mark as done, sales stats
- Two-way support chat and user blocking
- Order history and remaining subscription days (SQLite)
- Required channel membership

## Tech
Python, python-telegram-bot, httpx, SQLite, systemd

## Setup
1. `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and fill it in
3. Make the bot an admin of your channel
4. `python bot.py`
