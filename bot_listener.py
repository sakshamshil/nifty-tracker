"""
Telegram Bot Command Listener
Responds to on-demand commands like /current, /status, /help
Run this separately from nifty_monitor.py - it listens 24/7
"""

import yfinance as yf
import json
import os
import requests
import time
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configuration
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
ETF_SYMBOL = os.getenv("ETF_SYMBOL", "NIFTYBEES.NS")
STATE_FILE = "deployment_state.json"

# Track last processed update to avoid duplicates
last_update_id = 0

def load_state():
    """Load deployment state from file"""
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r') as f:
            return json.load(f)
    return {
        "cash_pool": 0,
        "last_deployment_date": None,
        "days_since_deployment": 0,
        "deployment_history": []
    }

def get_nifty_data():
    """Fetch current Nifty data"""
    try:
        ticker = yf.Ticker(ETF_SYMBOL)
        data = ticker.history(period="60d")
        if data is None or len(data) == 0:
            return None, None, None

        current_price = data['Close'].iloc[-1]

        if len(data) >= 30:
            thirty_day_high = data.tail(30)['High'].max()
        else:
            thirty_day_high = data['High'].max()

        drop_percent = ((thirty_day_high - current_price) / thirty_day_high) * 100

        return current_price, thirty_day_high, drop_percent
    except Exception as e:
        print(f"Error fetching data: {e}")
        return None, None, None

def send_telegram(message):
    """Send message via Telegram"""
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "Markdown"
        }
        response = requests.post(url, data=payload, timeout=10)
        return response.status_code == 200
    except Exception as e:
        print(f"Error sending message: {e}")
        return False

def format_current_status():
    """Format current status message"""
    state = load_state()
    current_price, thirty_day_high, drop_percent = get_nifty_data()

    if current_price is None:
        return "❌ Error fetching Nifty data. Please try again later."

    # Calculate trigger prices
    trigger_5_percent = thirty_day_high * 0.95
    trigger_10_percent = thirty_day_high * 0.90

    # Calculate distance to triggers
    distance_to_5 = ((current_price - trigger_5_percent) / trigger_5_percent) * 100
    distance_to_10 = ((current_price - trigger_10_percent) / trigger_10_percent) * 100

    # Calculate 90-day timer
    days_remaining = 90 - state["days_since_deployment"]

    # Build message
    msg = "📊 *Nifty Monitor - Current Status*\n"
    msg += f"_{datetime.now().strftime('%d-%b-%Y %I:%M %p')} IST_\n\n"

    msg += "*CURRENT STATUS:*\n"
    msg += f"💹 Price: ₹{current_price:,.2f}\n"
    msg += f"📈 30-Day High: ₹{thirty_day_high:,.2f}\n"
    msg += f"📉 Drop: {drop_percent:.2f}%\n\n"

    msg += "*PORTFOLIO:*\n"
    msg += f"💰 Cash Pool: ₹{state['cash_pool']:,}\n"
    msg += f"📅 Days Since Deploy: {state['days_since_deployment']}\n"

    if state['days_since_deployment'] > 0:
        msg += f"⏰ 90-Day Timer: {days_remaining} days left\n\n"
    else:
        msg += f"⏰ 90-Day Timer: Not started\n\n"

    msg += "*TRIGGERS:*\n"
    msg += f"⚠️ 5% Trigger: ₹{trigger_5_percent:,.2f} ({abs(distance_to_5):.2f}% away)\n"
    msg += f"🔥 10% Trigger: ₹{trigger_10_percent:,.2f} ({abs(distance_to_10):.2f}% away)\n\n"

    # Deployment history
    if state.get('deployment_history') and len(state['deployment_history']) > 0:
        msg += "*RECENT DEPLOYMENTS:*\n"
        recent = state['deployment_history'][-3:]  # Last 3 deployments
        for d in recent:
            date = datetime.fromisoformat(d['date']).strftime('%d-%b-%Y')
            msg += f"• {date}: ₹{d['amount']:,} ({d['units']} units @ ₹{d['price']:.2f})\n"

    msg += "\n✅ _Monitoring Active_"

    return msg

def format_help_message():
    """Format help message"""
    msg = "🤖 *Nifty Monitor Bot - Commands*\n\n"
    msg += "*Available Commands:*\n"
    msg += "/current - Get current Nifty stats & portfolio\n"
    msg += "/status - Same as /current\n"
    msg += "/help - Show this help message\n\n"
    msg += "💡 *About:*\n"
    msg += "This bot monitors Nifty 50 and sends alerts when:\n"
    msg += "• 5% dip from 30-day high\n"
    msg += "• 10% dip from 30-day high\n"
    msg += "• 90 days since last deployment\n\n"
    msg += "Automated checks run twice daily at 12:30 PM and 4:00 PM IST."

    return msg

def get_updates():
    """Get new messages from Telegram"""
    global last_update_id

    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"
        params = {
            "offset": last_update_id + 1,
            "timeout": 30
        }
        response = requests.get(url, params=params, timeout=35)

        if response.status_code == 200:
            return response.json()
        return None
    except Exception as e:
        print(f"Error getting updates: {e}")
        return None

def process_message(message):
    """Process incoming message and respond to commands"""
    if 'text' not in message:
        return

    text = message['text'].strip().lower()

    # Only respond to commands from your chat
    if str(message['chat']['id']) != TELEGRAM_CHAT_ID:
        return

    print(f"Received command: {text}")

    if text in ['/current', '/status']:
        response = format_current_status()
        send_telegram(response)

    elif text == '/help':
        response = format_help_message()
        send_telegram(response)

    elif text == '/start':
        response = "👋 Welcome to Nifty Monitor Bot!\n\nUse /help to see available commands."
        send_telegram(response)

def main():
    """Main bot loop"""
    global last_update_id

    print("="*60)
    print("Telegram Bot Listener Started")
    print(f"Listening for commands from Chat ID: {TELEGRAM_CHAT_ID}")
    print("Press Ctrl+C to stop")
    print("="*60)

    while True:
        try:
            updates = get_updates()

            if updates and updates.get('ok') and updates.get('result'):
                for update in updates['result']:
                    last_update_id = update['update_id']

                    if 'message' in update:
                        process_message(update['message'])

            time.sleep(1)  # Small delay to avoid hammering the API

        except KeyboardInterrupt:
            print("\n\nBot listener stopped by user.")
            break
        except Exception as e:
            print(f"Error in main loop: {e}")
            time.sleep(5)  # Wait before retrying

if __name__ == "__main__":
    main()
