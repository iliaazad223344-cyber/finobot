# FinoBot

> **Need a custom Telegram bot?** I build Telegram bots tailored to your needs.\n> Contact me on Telegram: **[@IliaAzad](https://t.me/IliaAzad)**\n\nA Persian-language Telegram shop bot built with Python.

## Features
- Telegram Premium, Stars, Gifts, VPN, and local-network configuration orders
- USDT-to-rial pricing through the Nobitex API
- Receipt review and admin approval/rejection workflow
- Customer support chat, user blocking, and admin reports
- Customer order tracking codes and order history
- SQLite database with automatic pre-migration startup backups
- Rotating application logs

## Setup

Run these commands from the repository root:

1. Create and activate a virtual environment.
2. Install dependencies:

   ```bash
   pip install -r finobot-github/requirements.txt
   ```

3. Copy the root environment template and edit it:

   ```bash
   cp .env.example .env
   ```

   On Windows PowerShell:

   ```powershell
   Copy-Item .env.example .env
   ```

4. Fill in all required values, including the bot token, numeric admin ID, 16-digit card number, card holder name, and channel settings. Keep the real `.env` file private.
5. Make the bot an administrator of the channel so it can check membership.
6. Start the bot:

   ```bash
   python finobot-github/bot.py
   ```

The SQLite database and backups are stored beside `bot.py`. The bot keeps the 10 newest automatic database backups. Backups and logs must remain private.

For the full project description and setup notes, see the [repository README](../README.md).\n\n## Custom Telegram Bot Development\n\nNeed a Telegram bot for your business or project? I build custom Telegram bots.\n\n**Contact: [@IliaAzad](https://t.me/IliaAzad)**
