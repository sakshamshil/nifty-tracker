"""
Nifty 50 Tactical Deployment Alert System
Monitors Nifty 50, tracks 1-year highs, sends alerts via Telegram > SMS > Email
"""

import yfinance as yf
import pandas as pd
import requests
from datetime import datetime, timedelta
from twilio.rest import Client
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
import json
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ============================================================================
# CONFIGURATION - LOADED FROM .env FILE
# ============================================================================

# Telegram Config
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# Twilio Config
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_FROM_NUMBER = os.getenv("TWILIO_FROM_NUMBER")
YOUR_PHONE_NUMBER = os.getenv("YOUR_PHONE_NUMBER")

# Email Config
GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
ALERT_EMAIL = os.getenv("ALERT_EMAIL")

# Investment Config
INITIAL_CASH_POOL = int(os.getenv("INITIAL_CASH_POOL", "20000"))  # Default ₹20,000
MONTHLY_SURPLUS = int(os.getenv("MONTHLY_SURPLUS", "20000"))  # Default ₹20,000

# Tickers to monitor
NIFTY_SYMBOL = os.getenv("NIFTY_SYMBOL", "NIFTYBEES.NS")  # Nifty BeES
SP500_SYMBOL = os.getenv("SP500_SYMBOL", "VOOG")  # Vanguard S&P 500 Growth ETF

# File paths
STATE_FILE = "deployment_state.json"
LOG_FILE = "deployment_log.csv"

# ============================================================================
# STATE MANAGEMENT
# ============================================================================

def load_state():
    """Load deployment state from file"""
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r') as f:
            return json.load(f)
    return {
        "cash_pool": 0,
        "last_deployment_date": None,
        "last_monthly_addition": None,
        "deployment_history": [],
        "days_since_deployment": 0,
        "last_1year_high": None,
        "last_check_date": None
    }

def save_state(state):
    """Save deployment state to file"""
    with open(STATE_FILE, 'w') as f:
        json.dump(state, f, indent=2)

def update_cash_pool(state):
    """Add ₹20k monthly to cash pool"""
    today = datetime.now()
    last_addition = state.get("last_monthly_addition")

    if last_addition:
        last_date = datetime.fromisoformat(last_addition)
        # Check if we've crossed into a new month
        if today.month != last_date.month or today.year != last_date.year:
            state["cash_pool"] += MONTHLY_SURPLUS
            state["last_monthly_addition"] = today.isoformat()
            log_activity("MONTHLY_ADDITION", f"Added ₹{MONTHLY_SURPLUS:,} to pool")
    else:
        # First run - use initial cash pool from .env
        state["cash_pool"] = INITIAL_CASH_POOL
        state["last_monthly_addition"] = today.isoformat()
        log_activity("FIRST_RUN", f"Starting cash pool: ₹{INITIAL_CASH_POOL:,}")

    return state

# ============================================================================
# DATA FETCHING
# ============================================================================

def get_ticker_data(symbol, days=365):
    """Fetch ticker data from Yahoo Finance"""
    try:
        ticker = yf.Ticker(symbol)
        data = ticker.history(period=f"{days}d")
        return data
    except Exception as e:
        print(f"Error fetching data for {symbol}: {e}")
        return None

def calculate_1year_high(data):
    """Calculate 1-year high"""
    if data is None or len(data) < 200:  # At least ~8 months of data
        return None

    # Use full dataset for 1-year high
    return data['High'].max()

def get_current_price(data):
    """Get most recent closing price"""
    if data is None or len(data) == 0:
        return None
    return data['Close'].iloc[-1]

def get_ticker_stats(symbol, name):
    """Get stats for a ticker"""
    data = get_ticker_data(symbol)
    if data is None:
        return None

    current_price = get_current_price(data)
    one_year_high = calculate_1year_high(data)

    if current_price is None or one_year_high is None:
        return None

    drop_percent = ((one_year_high - current_price) / one_year_high) * 100

    return {
        "name": name,
        "symbol": symbol,
        "current_price": current_price,
        "one_year_high": one_year_high,
        "drop_percent": drop_percent,
        "trigger_5_percent": one_year_high * 0.95,
        "trigger_10_percent": one_year_high * 0.90
    }

# ============================================================================
# ALERT SYSTEM
# ============================================================================

def send_telegram(message):
    """Send Telegram notification"""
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
        print(f"Telegram failed: {e}")
        return False

def send_sms(message):
    """Send SMS via Twilio"""
    try:
        client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        msg = client.messages.create(
            body=message,
            from_=TWILIO_FROM_NUMBER,
            to=YOUR_PHONE_NUMBER
        )
        return msg.sid is not None
    except Exception as e:
        print(f"SMS failed: {e}")
        return False

def send_email(subject, message):
    """Send email via Gmail"""
    try:
        msg = MIMEMultipart()
        msg['From'] = GMAIL_ADDRESS
        msg['To'] = ALERT_EMAIL
        msg['Subject'] = subject

        msg.attach(MIMEText(message, 'plain'))

        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"Email failed: {e}")
        return False

def send_alert_cascade(alert_type, details):
    """Send alert via Telegram > SMS > Email cascade"""

    # Format messages
    tg_message = format_telegram_message(alert_type, details)
    sms_message = format_sms_message(alert_type, details)
    email_subject, email_body = format_email_message(alert_type, details)

    # Cascade: Try Telegram first
    tg_success = send_telegram(tg_message)

    if not tg_success:
        # Fallback to SMS
        sms_success = send_sms(sms_message)

        if not sms_success:
            # Final fallback to email
            send_email(email_subject, email_body)

    # Always send email as audit trail
    send_email(email_subject, email_body)

    log_activity("ALERT_SENT", f"Type: {alert_type}, TG: {tg_success}")

def format_telegram_message(alert_type, details):
    """Format rich Telegram message"""
    emoji_map = {
        "5_PERCENT_DIP": "🚨",
        "10_PERCENT_DIP": "🔥",
        "90_DAY_TIMEOUT": "⏰"
    }

    emoji = emoji_map.get(alert_type, "📊")
    currency = "₹" if "Nifty" in details.get('ticker_name', '') else "$"

    msg = f"{emoji} *DEPLOYMENT ALERT*\n\n"
    msg += f"*Ticker:* {details.get('ticker_name', 'N/A')} ({details.get('ticker_symbol', 'N/A')})\n"
    msg += f"*Trigger:* {alert_type.replace('_', ' ')}\n"
    msg += f"*Date:* {datetime.now().strftime('%d-%b-%Y %I:%M %p')}\n\n"
    msg += f"📉 *Current Price:* {currency}{details['current_price']:,.2f}\n"
    msg += f"📈 *1-Year High:* {currency}{details['one_year_high']:,.2f}\n"
    msg += f"📊 *Drop:* {details['drop_percent']:.2f}%\n\n"
    msg += f"💰 *DEPLOY:* ₹{details['deploy_amount']:,}\n"
    msg += f"📦 *Units to Buy:* {details['units_to_buy']}\n"
    msg += f"💵 *Est. Price/Unit:* {currency}{details['current_price']:,.2f}\n\n"
    msg += f"💼 *Remaining Cash:* ₹{details['remaining_cash']:,}\n"

    if details.get('next_trigger'):
        msg += f"⏭️ *Next Trigger:* {details['next_trigger']}\n"

    msg += f"\n🔔 Notification sent via Telegram"

    return msg

def format_sms_message(alert_type, details):
    """Format concise SMS message"""
    currency = "₹" if "Nifty" in details.get('ticker_name', '') else "$"
    msg = f"{details.get('ticker_symbol', 'ALERT')}: {alert_type.replace('_', ' ')}\n"
    msg += f"Deploy: ₹{details['deploy_amount']:,}\n"
    msg += f"Buy {details['units_to_buy']} units @ {currency}{details['current_price']:,.0f}\n"
    msg += f"Drop: {details['drop_percent']:.1f}%"
    return msg

def format_email_message(alert_type, details):
    """Format detailed email message"""
    currency = "₹" if "Nifty" in details.get('ticker_name', '') else "$"
    ticker_name = details.get('ticker_name', 'N/A')
    ticker_symbol = details.get('ticker_symbol', 'N/A')

    subject = f"🚨 {ticker_name} Alert: Deploy ₹{details['deploy_amount']:,}"

    body = f"""
TACTICAL DEPLOYMENT ALERT - {ticker_name}
{'='*50}

TICKER: {ticker_symbol}
TRIGGER: {alert_type.replace('_', ' ')}
Date/Time: {datetime.now().strftime('%d-%b-%Y %I:%M %p')}

MARKET DATA:
- Current Price: {currency}{details['current_price']:,.2f}
- 1-Year High: {currency}{details['one_year_high']:,.2f}
- Price Drop: {details['drop_percent']:.2f}%

DEPLOYMENT INSTRUCTIONS:
- Amount to Deploy: ₹{details['deploy_amount']:,}
- Units to Buy: {details['units_to_buy']} units
- Estimated Cost per Unit: {currency}{details['current_price']:,.2f}

PORTFOLIO STATUS:
- Remaining Cash Pool: ₹{details['remaining_cash']:,}
- Days Since Last Deployment: {details.get('days_since_deployment', 0)}

ACTION REQUIRED:
1. Open your broker app
2. Place BUY order for {ticker_symbol}
3. Quantity: {details['units_to_buy']} units
4. Order Type: Market or Limit (your choice)

{'='*50}
This is an automated alert from your dual ticker monitoring system.
"""

    return subject, body

def send_heartbeat(nifty_stats, sp500_stats, state):
    """Send daily status update via Telegram (heartbeat check) for both tickers"""

    # Calculate 90-day timer
    days_remaining = 90 - state["days_since_deployment"]

    # Build heartbeat message
    msg = "📊 *Dual Monitor Check*\n"
    msg += f"{datetime.now().strftime('%d-%b-%Y %I:%M %p')} IST\n\n"

    # Nifty 50 Status
    if nifty_stats:
        msg += "*🇮🇳 NIFTY 50 (NIFTYBEES):*\n"
        msg += f"💹 Price: ₹{nifty_stats['current_price']:,.2f}\n"
        msg += f"📈 1-Year High: ₹{nifty_stats['one_year_high']:,.2f}\n"
        msg += f"📉 Drop: {nifty_stats['drop_percent']:.2f}%\n"
        distance_5 = ((nifty_stats['current_price'] - nifty_stats['trigger_5_percent']) / nifty_stats['trigger_5_percent']) * 100
        distance_10 = ((nifty_stats['current_price'] - nifty_stats['trigger_10_percent']) / nifty_stats['trigger_10_percent']) * 100
        msg += f"⚠️ 5% Trigger: ₹{nifty_stats['trigger_5_percent']:,.2f} ({abs(distance_5):.2f}% away)\n"
        msg += f"🔥 10% Trigger: ₹{nifty_stats['trigger_10_percent']:,.2f} ({abs(distance_10):.2f}% away)\n\n"
    else:
        msg += "*🇮🇳 NIFTY 50:* ❌ Data unavailable\n\n"

    # S&P 500 Status
    if sp500_stats:
        msg += "*🇺🇸 S&P 500 (VOOG):*\n"
        msg += f"💹 Price: ${sp500_stats['current_price']:,.2f}\n"
        msg += f"📈 1-Year High: ${sp500_stats['one_year_high']:,.2f}\n"
        msg += f"📉 Drop: {sp500_stats['drop_percent']:.2f}%\n"
        distance_5 = ((sp500_stats['current_price'] - sp500_stats['trigger_5_percent']) / sp500_stats['trigger_5_percent']) * 100
        distance_10 = ((sp500_stats['current_price'] - sp500_stats['trigger_10_percent']) / sp500_stats['trigger_10_percent']) * 100
        msg += f"⚠️ 5% Trigger: ${sp500_stats['trigger_5_percent']:,.2f} ({abs(distance_5):.2f}% away)\n"
        msg += f"🔥 10% Trigger: ${sp500_stats['trigger_10_percent']:,.2f} ({abs(distance_10):.2f}% away)\n\n"
    else:
        msg += "*🇺🇸 S&P 500:* ❌ Data unavailable\n\n"

    # Portfolio Status
    msg += "*PORTFOLIO:*\n"
    msg += f"💰 Cash Pool: ₹{state['cash_pool']:,}\n"
    msg += f"📅 Days Since Deploy: {state['days_since_deployment']}\n"

    if state['days_since_deployment'] > 0:
        msg += f"⏰ 90-Day Timer: {days_remaining} days left\n\n"
    else:
        msg += f"⏰ 90-Day Timer: Not started\n\n"

    msg += "✅ Monitoring Active"

    # Send via Telegram only
    try:
        success = send_telegram(msg)
        if success:
            log_activity("HEARTBEAT", "Daily status sent via Telegram")
        else:
            log_activity("HEARTBEAT_FAILED", "Failed to send daily status")
    except Exception as e:
        log_activity("HEARTBEAT_ERROR", f"Error sending heartbeat: {e}")

# ============================================================================
# DEPLOYMENT LOGIC
# ============================================================================

def check_deployment_triggers(state):
    """Main logic to check if deployment should trigger for both tickers"""

    # Update cash pool with monthly additions
    state = update_cash_pool(state)

    # Fetch stats for both tickers
    nifty_stats = get_ticker_stats(NIFTY_SYMBOL, "Nifty 50")
    sp500_stats = get_ticker_stats(SP500_SYMBOL, "S&P 500")

    if nifty_stats is None and sp500_stats is None:
        log_activity("ERROR", "Failed to fetch data for both tickers")
        return state

    # Update days counter
    if state["last_deployment_date"]:
        last_deploy = datetime.fromisoformat(state["last_deployment_date"])
        state["days_since_deployment"] = (datetime.now() - last_deploy).days
    else:
        state["days_since_deployment"] = 0

    # Check which ticker has biggest dip
    triggered = False
    alert_type = None
    deploy_percent = 0
    ticker_to_deploy = None
    ticker_stats = None

    # Find the ticker with the biggest qualifying dip
    max_drop = 0
    for stats in [nifty_stats, sp500_stats]:
        if stats and stats['drop_percent'] > max_drop:
            max_drop = stats['drop_percent']
            ticker_stats = stats

    # 10% dip trigger (prioritize this)
    if max_drop >= 10:
        triggered = True
        alert_type = "10_PERCENT_DIP"
        deploy_percent = 50  # Deploy remaining 50%
        ticker_to_deploy = ticker_stats

    # 5% dip trigger
    elif max_drop >= 5:
        triggered = True
        alert_type = "5_PERCENT_DIP"
        deploy_percent = 50  # Deploy first 50%
        ticker_to_deploy = ticker_stats

    # 90-day timeout trigger (deploy to whichever has bigger drop)
    elif state["days_since_deployment"] >= 90 and state["cash_pool"] > 0:
        triggered = True
        alert_type = "90_DAY_TIMEOUT"
        deploy_percent = 50
        ticker_to_deploy = ticker_stats if ticker_stats else nifty_stats or sp500_stats

    # Execute deployment
    if triggered and ticker_to_deploy:
        deploy_amount = int(state["cash_pool"] * (deploy_percent / 100))
        units_to_buy = int(deploy_amount / ticker_to_deploy['current_price'])
        actual_deploy = units_to_buy * ticker_to_deploy['current_price']

        # Prepare alert details
        details = {
            "ticker_name": ticker_to_deploy['name'],
            "ticker_symbol": ticker_to_deploy['symbol'],
            "current_price": ticker_to_deploy['current_price'],
            "one_year_high": ticker_to_deploy['one_year_high'],
            "drop_percent": ticker_to_deploy['drop_percent'],
            "deploy_amount": int(actual_deploy),
            "units_to_buy": units_to_buy,
            "remaining_cash": state["cash_pool"] - actual_deploy,
            "days_since_deployment": state["days_since_deployment"]
        }

        # Add next trigger info
        if alert_type == "5_PERCENT_DIP":
            next_trigger_price = ticker_to_deploy['one_year_high'] * 0.90
            currency = "₹" if "Nifty" in ticker_to_deploy['name'] else "$"
            details["next_trigger"] = f"-10% at {currency}{next_trigger_price:,.2f}"

        # Send alerts
        send_alert_cascade(alert_type, details)

        # Update state
        state["cash_pool"] -= actual_deploy
        state["last_deployment_date"] = datetime.now().isoformat()
        state["days_since_deployment"] = 0
        state["deployment_history"].append({
            "date": datetime.now().isoformat(),
            "ticker": ticker_to_deploy['symbol'],
            "ticker_name": ticker_to_deploy['name'],
            "type": alert_type,
            "amount": int(actual_deploy),
            "units": units_to_buy,
            "price": float(ticker_to_deploy['current_price']),
            "drop_percent": float(ticker_to_deploy['drop_percent'])
        })

        currency = "₹" if "Nifty" in ticker_to_deploy['name'] else "$"
        log_activity("DEPLOYMENT", f"{ticker_to_deploy['symbol']} {alert_type}: {currency}{actual_deploy:,.0f} ({units_to_buy} units)")

    # Update last check
    state["last_check_date"] = datetime.now().isoformat()
    if nifty_stats:
        state["last_nifty_high"] = float(nifty_stats['one_year_high'])
    if sp500_stats:
        state["last_sp500_high"] = float(sp500_stats['one_year_high'])

    # Log status for both tickers
    log_messages = []
    if nifty_stats:
        log_messages.append(f"Nifty: ₹{nifty_stats['current_price']:,.2f} ({nifty_stats['drop_percent']:.2f}%)")
    if sp500_stats:
        log_messages.append(f"S&P: ${sp500_stats['current_price']:,.2f} ({sp500_stats['drop_percent']:.2f}%)")
    log_activity("CHECK", f"{', '.join(log_messages)}, Pool: ₹{state['cash_pool']:,}")

    # Send heartbeat notification (always, regardless of triggers)
    send_heartbeat(nifty_stats, sp500_stats, state)

    save_state(state)
    return state

# ============================================================================
# LOGGING
# ============================================================================

def log_activity(activity_type, details):
    """Log activity to CSV"""
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "type": activity_type,
        "details": details
    }

    # Create CSV if doesn't exist
    if not os.path.exists(LOG_FILE):
        df = pd.DataFrame(columns=["timestamp", "type", "details"])
        df.to_csv(LOG_FILE, index=False)

    # Append log
    df = pd.DataFrame([log_entry])
    df.to_csv(LOG_FILE, mode='a', header=False, index=False)

    print(f"[{log_entry['timestamp']}] {activity_type}: {details}")

# ============================================================================
# MAIN EXECUTION
# ============================================================================

def main():
    """Main execution function"""
    print(f"\n{'='*60}")
    print(f"Nifty 50 Tactical Deployment Monitor")
    print(f"Running at: {datetime.now().strftime('%d-%b-%Y %I:%M %p')}")
    print(f"{'='*60}\n")

    # Check if required environment variables are set
    required_vars = [
        "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
        "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN",
        "TWILIO_FROM_NUMBER", "YOUR_PHONE_NUMBER",
        "GMAIL_ADDRESS", "GMAIL_APP_PASSWORD", "ALERT_EMAIL"
    ]

    missing_vars = [var for var in required_vars if not os.getenv(var)]

    if missing_vars:
        print("⚠️  WARNING: Missing environment variables:")
        for var in missing_vars:
            print(f"   - {var}")
        print("\n   Please update your .env file with real values.\n")
        return

    try:
        state = load_state()
        state = check_deployment_triggers(state)
        print("\n✅ Check completed successfully\n")
    except Exception as e:
        print(f"\n❌ Error during execution: {e}\n")
        log_activity("ERROR", str(e))

if __name__ == "__main__":
    main()