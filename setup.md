# Nifty 50 Monitor - Setup Guide

## Prerequisites
- Python 3.10+
- A Telegram account
- A Gmail account
- A Twilio account (for SMS alerts)
- PythonAnywhere account (free tier works)

---

## Part 1: Get API Credentials

### 1. Telegram Bot Setup (5 minutes)

**Step 1: Create Bot**
1. Open Telegram and search for `@BotFather`
2. Send `/newbot`
3. Enter bot name: `Nifty Alert Bot` (or any name you prefer)
4. Enter username: `your_nifty_alert_bot` (must end with 'bot')
5. Copy the **Bot Token** (looks like: `1234567890:ABCdefGHIjklMNOpqrsTUVwxyz`)

**Step 2: Get Chat ID**
1. Send any message to your new bot (just say "Hi")
2. Open this URL in browser (replace `<YOUR_BOT_TOKEN>`):
   ```
   https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates
   ```
3. Find `"chat":{"id":123456789` in the response
4. Copy that number - this is your **Chat ID**

**Add to .env:**
```
TELEGRAM_BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrsTUVwxyz
TELEGRAM_CHAT_ID=123456789
```

---

### 2. Twilio SMS Setup (10 minutes)

**Step 1: Create Account**
1. Go to https://www.twilio.com/try-twilio
2. Sign up (free trial gives $15 credit = ~2,400 SMS)
3. Verify your email and phone number

**Step 2: Get Credentials**
1. From Twilio Console dashboard, copy:
   - **Account SID** (starts with `AC...`)
   - **Auth Token** (click "View" to reveal)

**Step 3: Get Phone Number**
1. Go to **Phone Numbers** → **Manage** → **Buy a number**
2. Select country: **United States**
3. Check **SMS** capability
4. Click **Buy** (free with trial credit)
5. Copy your new number (format: `+12345678900`)

**Step 4: Verify Your Phone**
1. Go to **Phone Numbers** → **Verified Caller IDs**
2. Click **Add new Caller ID**
3. Enter your Indian mobile: `+919876543210` (with +91)
4. Verify via SMS code

**Add to .env:**
```
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_auth_token_here
TWILIO_FROM_NUMBER=+12345678900
YOUR_PHONE_NUMBER=+919876543210
```

---

### 3. Gmail App Password (3 minutes)

**Step 1: Enable 2-Factor Authentication**
1. Go to https://myaccount.google.com/security
2. Enable **2-Step Verification** if not already enabled

**Step 2: Create App Password**
1. Go to https://myaccount.google.com/apppasswords
2. Select app: **Mail**
3. Select device: **Other (Custom name)**
4. Type: `Nifty Monitor`
5. Click **Generate**
6. Copy the **16-character password** (like: `abcd efgh ijkl mnop`)
7. Remove spaces: `abcdefghijklmnop`

**Add to .env:**
```
GMAIL_ADDRESS=your.email@gmail.com
GMAIL_APP_PASSWORD=abcdefghijklmnop
ALERT_EMAIL=your.email@gmail.com
```

---

## Part 2: Local Testing

### 1. Update .env File
Open `.env` and replace all placeholders with your actual values:

```bash
TELEGRAM_BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrsTUVwxyz
TELEGRAM_CHAT_ID=123456789

TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_actual_token
TWILIO_FROM_NUMBER=+12345678900
YOUR_PHONE_NUMBER=+919876543210

GMAIL_ADDRESS=your.email@gmail.com
GMAIL_APP_PASSWORD=abcdefghijklmnop
ALERT_EMAIL=your.email@gmail.com

MONTHLY_SURPLUS=20000
ETF_SYMBOL=NIFTYBEES.NS
```

### 2. Test Locally
```bash
# Activate virtual environment
source .venv/bin/activate

# Run the script
python nifty_monitor.py
```

**Expected output:**
```
============================================================
Nifty 50 Tactical Deployment Monitor
Running at: 22-Oct-2025 08:00 PM
============================================================

[2025-10-22T20:00:15] MONTHLY_ADDITION: Added ₹20,000 to pool
[2025-10-22T20:00:18] CHECK: Price: ₹245.50, Drop: 2.34%, Pool: ₹20,000

✅ Check completed successfully
```

You should receive an email with the status.

---

## Part 3: Deploy to PythonAnywhere

### 1. Create PythonAnywhere Account
1. Go to https://www.pythonanywhere.com
2. Click **Pricing & signup**
3. Select **Create a Beginner account** (FREE)
4. Verify your email

### 2. Upload Files

**Step 1: Create Directory**
1. Go to **Files** tab
2. Navigate to `/home/yourusername/`
3. Click **New directory**: `nifty_monitor`
4. Click into `nifty_monitor` folder

**Step 2: Upload Files**
Upload these 3 files:
- `nifty_monitor.py`
- `requirements.txt`
- `.env`

**To upload:**
- Click **Upload a file**
- Select each file from your local machine
- Click **Upload**

### 3. Install Dependencies

**Step 1: Open Bash Console**
1. Go to **Consoles** tab
2. Click **$ Bash**

**Step 2: Install Libraries**
```bash
cd nifty_monitor
pip install --user -r requirements.txt
```

Wait 2-3 minutes for installation to complete.

### 4. Test Run

In the same Bash console:
```bash
python nifty_monitor.py
```

Check for:
- ✅ No error messages
- ✅ "Check completed successfully"
- ✅ Email received

### 5. Schedule Automated Runs

**Important:** PythonAnywhere uses UTC time. Convert IST to UTC:
- **12:30 PM IST** = **7:00 AM UTC**
- **4:00 PM IST** = **10:30 AM UTC**

**Step 1: Create First Scheduled Task**
1. Go to **Tasks** tab
2. Create new scheduled task:
   - **Command:** `python /home/yourusername/nifty_monitor/nifty_monitor.py`
   - **Hour (UTC):** `7`
   - **Minute:** `0`
   - Click **Create**

**Step 2: Create Second Scheduled Task**
1. Create another scheduled task:
   - **Command:** `python /home/yourusername/nifty_monitor/nifty_monitor.py`
   - **Hour (UTC):** `10`
   - **Minute:** `30`
   - Click **Create**

**Note:** Free tier allows only 1 scheduled task. To run twice daily, upgrade to **Hacker plan** ($5/month).

### 6. Verify Schedule

Your script will now run automatically:
- **7:00 AM UTC (12:30 PM IST)** - Mid-day check
- **10:30 AM UTC (4:00 PM IST)** - End-of-day check

Check **Tasks** tab to see:
- Last run time
- Status (success/failure)
- Output logs

---

## Part 4: Monitoring & Maintenance

### Check Logs
1. Go to **Files** tab
2. Navigate to `nifty_monitor` folder
3. View files:
   - `deployment_log.csv` - All activity logs
   - `deployment_state.json` - Current state (cash pool, last deployment, etc.)

### View Deployment History
```bash
cat deployment_log.csv
```

### Check Current State
```bash
cat deployment_state.json
```

### Manual Run (if needed)
```bash
cd ~/nifty_monitor
python nifty_monitor.py
```

---

## Troubleshooting

### Script not running?
**Check 1: Verify file path**
```bash
ls ~/nifty_monitor/nifty_monitor.py
```

**Check 2: Test manually**
```bash
cd ~/nifty_monitor
python nifty_monitor.py
```

**Check 3: Check for errors in Tasks tab output**

### Not receiving alerts?
**Telegram:**
- Verify bot token is correct
- Ensure you sent a message to bot first
- Check Chat ID is correct

**SMS:**
- Verify phone number is verified in Twilio
- Check Twilio balance (trial credit)
- Ensure numbers have country codes

**Email:**
- Use App Password, not regular password
- Check spam folder
- Verify 2FA is enabled

### "Missing environment variables" error
Run this to check .env file:
```bash
cat ~/nifty_monitor/.env
```

Ensure all values are filled (no placeholders like `YOUR_BOT_TOKEN_HERE`).

---

## Customization

### Change Monthly Investment Amount
Edit `.env`:
```
MONTHLY_SURPLUS=25000
```

### Change Trigger Thresholds
Edit `nifty_monitor.py`, find line ~340:
```python
# 10% dip trigger
if drop_percent >= 10:    # Change to 8 or 12
    ...

# 5% dip trigger
elif drop_percent >= 5:   # Change to 3 or 7
    ...
```

### Change 90-Day Rule
Edit `nifty_monitor.py`, find line ~352:
```python
elif state["days_since_deployment"] >= 90:  # Change to 60 or 120
    ...
```

After changes:
1. Re-upload `nifty_monitor.py` to PythonAnywhere
2. No need to restart - next scheduled run will use new code

---

## Cost Summary

| Service | Cost |
|---------|------|
| Telegram | FREE |
| Gmail | FREE |
| Twilio (trial) | FREE ($15 credit) |
| Twilio (after trial) | ~₹0.50/SMS × 10/year = ₹5/year |
| PythonAnywhere (free) | FREE (1 task only) |
| PythonAnywhere (Hacker) | $5/month = ₹400/month |

**Recommended:** Start with free tier (one daily check at 4 PM). Upgrade later if needed.

---

## Support

**Common Issues:**
- Missing environment variables → Fill all fields in `.env`
- Import errors → Run `pip install --user -r requirements.txt`
- Timezone issues → PythonAnywhere uses UTC (IST - 5:30)
- Free tier limitations → Upgrade to $5/month for unlimited tasks

**Test the system:**
```bash
python nifty_monitor.py
```

If successful, you'll see deployment logs and receive alerts!

---

## What Happens Next?

1. **Daily Monitoring:** Script checks Nifty 50 price twice daily
2. **Monthly Addition:** ₹20,000 added to cash pool automatically
3. **Trigger Alerts:** Get notified when 5%/10% dips occur
4. **Manual Action:** You buy units via broker when alerted
5. **Automatic Tracking:** System updates cash pool and logs everything

Expected triggers: **4-6 times per year**

---

## Part 5: Telegram Bot Commands (Optional)

### On-Demand Status Checks

You can check your portfolio anytime by sending commands to your Telegram bot!

**Available Commands:**
- `/current` - Get current Nifty stats & portfolio
- `/status` - Same as /current
- `/help` - Show available commands

### How to Enable Bot Commands

**Option 1: Run Locally (Testing)**
```bash
source .venv/bin/activate
python bot_listener.py
```

Bot will listen for your commands 24/7. Press Ctrl+C to stop.

**Option 2: Run on PythonAnywhere (Always On)**

**Note:** Free tier doesn't support always-on tasks. You need **Hacker plan** ($5/month) for this feature.

1. Upload `bot_listener.py` to PythonAnywhere
2. Go to **Web** tab
3. Create a new **Flask** web app (this keeps your account active)
4. Go to **Consoles** tab
5. Open **Bash console**
6. Run:
```bash
cd ~/nifty_monitor
nohup python bot_listener.py > bot.log 2>&1 &
```

This runs the bot in the background. To check if it's running:
```bash
ps aux | grep bot_listener
```

To stop it:
```bash
pkill -f bot_listener.py
```

### What You Get

**Send `/current` to your bot, get instant response:**
```
📊 Nifty Monitor - Current Status
23-Oct-2025 09:30 AM IST

CURRENT STATUS:
💹 Price: ₹291.87
📈 30-Day High: ₹295.30
📉 Drop: 1.16%

PORTFOLIO:
💰 Cash Pool: ₹2,70,000
📅 Days Since Deploy: 0
⏰ 90-Day Timer: Not started

TRIGGERS:
⚠️ 5% Trigger: ₹280.53 (4.04% away)
🔥 10% Trigger: ₹265.77 (9.82% away)

RECENT DEPLOYMENTS:
• 15-Sep-2025: ₹1,35,000 (580 units @ ₹232.76)

✅ Monitoring Active
```

**Cost:** FREE (uses same Telegram bot, no extra cost)

---

Good luck with your tactical deployment strategy! 🚀
