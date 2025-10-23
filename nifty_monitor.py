"""
Nifty 50 Tactical Deployment Alert System
Monitors Nifty 50, tracks 30-day highs, sends alerts via Telegram > SMS > Email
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
ETF_SYMBOL = os.getenv("ETF_SYMBOL", "NIFTYBEES.NS")  # Default Nifty BeES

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
        "last_30day_high": None,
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

def get_nifty_data(days=60):
    """Fetch Nifty BeES data from Yahoo Finance"""
    try:
        ticker = yf.Ticker(ETF_SYMBOL)
        data = ticker.history(period=f"{days}d")
        return data
    except Exception as e:
        print(f"Error fetching data: {e}")
        return None

def calculate_30day_high(data):
    """Calculate rolling 30-day high"""
    if data is None or len(data) < 30:
        return None

    last_30_days = data.tail(30)
    return last_30_days['High'].max()

def get_current_price(data):
    """Get most recent closing price"""
    if data is None or len(data) == 0:
        return None
    return data['Close'].iloc[-1]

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

    msg = f"{emoji} *NIFTY 50 DEPLOYMENT ALERT*\n\n"
    msg += f"*Trigger:* {alert_type.replace('_', ' ')}\n"
    msg += f"*Date:* {datetime.now().strftime('%d-%b-%Y %I:%M %p')}\n\n"
    msg += f"📉 *Current Price:* ₹{details['current_price']:,.2f}\n"
    msg += f"📈 *30-Day High:* ₹{details['thirty_day_high']:,.2f}\n"
    msg += f"📊 *Drop:* {details['drop_percent']:.2f}%\n\n"
    msg += f"💰 *DEPLOY:* ₹{details['deploy_amount']:,}\n"
    msg += f"📦 *Units to Buy:* {details['units_to_buy']}\n"
    msg += f"💵 *Est. Price/Unit:* ₹{details['current_price']:,.2f}\n\n"
    msg += f"💼 *Remaining Cash:* ₹{details['remaining_cash']:,}\n"

    if details.get('next_trigger'):
        msg += f"⏭️ *Next Trigger:* {details['next_trigger']}\n"

    msg += f"\n🔔 Notification sent via Telegram"

    return msg

def format_sms_message(alert_type, details):
    """Format concise SMS message"""
    msg = f"NIFTY ALERT: {alert_type.replace('_', ' ')}\n"
    msg += f"Deploy: ₹{details['deploy_amount']:,}\n"
    msg += f"Buy {details['units_to_buy']} units @ ₹{details['current_price']:,.0f}\n"
    msg += f"Drop: {details['drop_percent']:.1f}%"
    return msg

def format_email_message(alert_type, details):
    """Format detailed email message"""
    subject = f"🚨 Nifty 50 Alert: Deploy ₹{details['deploy_amount']:,}"

    body = f"""
NIFTY 50 TACTICAL DEPLOYMENT ALERT
{'='*50}

TRIGGER: {alert_type.replace('_', ' ')}
Date/Time: {datetime.now().strftime('%d-%b-%Y %I:%M %p')}

MARKET DATA:
- Current Nifty BeES Price: ₹{details['current_price']:,.2f}
- 30-Day High: ₹{details['thirty_day_high']:,.2f}
- Price Drop: {details['drop_percent']:.2f}%

DEPLOYMENT INSTRUCTIONS:
- Amount to Deploy: ₹{details['deploy_amount']:,}
- Units to Buy: {details['units_to_buy']} units
- Estimated Cost per Unit: ₹{details['current_price']:,.2f}

PORTFOLIO STATUS:
- Remaining Cash Pool: ₹{details['remaining_cash']:,}
- Days Since Last Deployment: {details.get('days_since_deployment', 0)}

ACTION REQUIRED:
1. Open your broker app (Zerodha/etc.)
2. Place BUY order for NIFTYBEES
3. Quantity: {details['units_to_buy']} units
4. Order Type: Market or Limit (your choice)

{'='*50}
This is an automated alert from your Nifty 50 monitoring system.
"""

    return subject, body

def send_heartbeat(current_price, thirty_day_high, drop_percent, state):
    """Send daily status update via Telegram (heartbeat check)"""

    # Calculate trigger prices
    trigger_5_percent = thirty_day_high * 0.95
    trigger_10_percent = thirty_day_high * 0.90

    # Calculate distance to triggers
    distance_to_5 = ((current_price - trigger_5_percent) / trigger_5_percent) * 100
    distance_to_10 = ((current_price - trigger_10_percent) / trigger_10_percent) * 100

    # Calculate 90-day timer
    days_remaining = 90 - state["days_since_deployment"]

    # Build heartbeat message
    msg = "📊 *Nifty Monitor Check*\n"
    msg += f"{datetime.now().strftime('%d-%b-%Y %I:%M %p')} IST\n\n"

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
    """Main logic to check if deployment should trigger"""

    # Update cash pool with monthly additions
    state = update_cash_pool(state)

    # Fetch data
    data = get_nifty_data()
    if data is None:
        log_activity("ERROR", "Failed to fetch Nifty data")
        return state

    current_price = get_current_price(data)
    thirty_day_high = calculate_30day_high(data)

    if current_price is None or thirty_day_high is None:
        log_activity("ERROR", "Invalid price data")
        return state

    # Calculate drop percentage
    drop_percent = ((thirty_day_high - current_price) / thirty_day_high) * 100

    # Update days counter
    if state["last_deployment_date"]:
        last_deploy = datetime.fromisoformat(state["last_deployment_date"])
        state["days_since_deployment"] = (datetime.now() - last_deploy).days
    else:
        state["days_since_deployment"] = 0

    # Check triggers
    triggered = False
    alert_type = None
    deploy_percent = 0

    # 10% dip trigger (prioritize this)
    if drop_percent >= 10:
        triggered = True
        alert_type = "10_PERCENT_DIP"
        deploy_percent = 50  # Deploy remaining 50%

    # 5% dip trigger
    elif drop_percent >= 5:
        triggered = True
        alert_type = "5_PERCENT_DIP"
        deploy_percent = 50  # Deploy first 50%

    # 90-day timeout trigger
    elif state["days_since_deployment"] >= 90 and state["cash_pool"] > 0:
        triggered = True
        alert_type = "90_DAY_TIMEOUT"
        deploy_percent = 50

    # Execute deployment
    if triggered:
        deploy_amount = int(state["cash_pool"] * (deploy_percent / 100))
        units_to_buy = int(deploy_amount / current_price)
        actual_deploy = units_to_buy * current_price

        # Prepare alert details
        details = {
            "current_price": current_price,
            "thirty_day_high": thirty_day_high,
            "drop_percent": drop_percent,
            "deploy_amount": int(actual_deploy),
            "units_to_buy": units_to_buy,
            "remaining_cash": state["cash_pool"] - actual_deploy,
            "days_since_deployment": state["days_since_deployment"]
        }

        # Add next trigger info
        if alert_type == "5_PERCENT_DIP":
            next_trigger_price = thirty_day_high * 0.90
            details["next_trigger"] = f"-10% at ₹{next_trigger_price:,.2f}"

        # Send alerts
        send_alert_cascade(alert_type, details)

        # Update state
        state["cash_pool"] -= actual_deploy
        state["last_deployment_date"] = datetime.now().isoformat()
        state["days_since_deployment"] = 0
        state["deployment_history"].append({
            "date": datetime.now().isoformat(),
            "type": alert_type,
            "amount": int(actual_deploy),
            "units": units_to_buy,
            "price": float(current_price),
            "drop_percent": float(drop_percent)
        })

        log_activity("DEPLOYMENT", f"{alert_type}: ₹{actual_deploy:,} ({units_to_buy} units)")

    # Update last check
    state["last_check_date"] = datetime.now().isoformat()
    state["last_30day_high"] = float(thirty_day_high)

    # Log status
    log_activity("CHECK", f"Price: ₹{current_price:,.2f}, Drop: {drop_percent:.2f}%, Pool: ₹{state['cash_pool']:,}")

    # Send heartbeat notification (always, regardless of triggers)
    send_heartbeat(current_price, thirty_day_high, drop_percent, state)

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
