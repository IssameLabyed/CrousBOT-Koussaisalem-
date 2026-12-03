# 🏠 CROUS Housing Telegram Notifier Bot (Paris / 42 Paris / Île-de-France)

> **Original Owner & Author:** **Koussaisalem**

An ultra-fast, asynchronous Python bot designed to run 24/7 on a VPS. It continuously monitors the official CROUS platform (`trouverunlogement.lescrous.fr`), checks for new releases every **10–15 seconds**, filters for student housing within **60 km of 42 Paris** (covering **CROUS de Paris**, **CROUS de Créteil**, and **CROUS de Versailles**, with an **always-alert priority override for Cergy-Pontoise**), and instantly sends actionable Telegram alerts with direct booking links.

---

## ⚡ Key Features
- **10–15s Polling with Keep-Alive**: Catches lightning-fast drops that vanish in under a minute without opening new handshakes on every request.
- **60 km Île-de-France Radius + Cergy Priority**: Pre-configured for **42 Paris** (Porte de Clichy) up to **60 km**, plus an automatic priority override for **Cergy / Pontoise / Neuville-sur-Oise** residences.
- **Academy & Rent Parsing**: Displays the CROUS academy (`Paris`, `Créteil`, `Versailles`) and extracts monthly rent directly from `occupationModes`.
- **Interactive Telegram Commands**: `/cities`, `/city`, `/schools`, `/distance`, `/transit`, `/addschool`, `/status`, `/check`, and `/test`.
- **Smart Paris Transit Estimator**: Recognizes high-speed direct transit lines to Porte de Clichy (Metro 14, Metro 13, RER C, Tram 3b) or uses the Île-de-France Mobilités API when `IDFM_API_KEY` is provided.
- **Zero-Duplicate Alerting**: SQLite database tracks seen listings and caches residence transit calculations.
- **Direct Deep-Linking**: Telegram buttons jump straight to the exact accommodation's reservation page and Google Maps.
- **Anti-Ban Protection**: Automatic cool-down and back-off if rate limits (HTTP 429/503) are encountered.

---

## 🚀 Quick Setup on your VPS

### 1. Prerequisites (Get Telegram Credentials)
1. Message **[@BotFather](https://t.me/BotFather)** on Telegram:
   - Send `/newbot`
   - Choose a name and username (e.g., `MyCrous42Bot`)
   - Copy the **Bot Token** (e.g. `7123456789:ABCdefGhI...`)
2. Message **[@userinfobot](https://t.me/userinfobot)** on Telegram:
   - Copy your **Id** (e.g. `123456789`)
3. Send any message to your new bot (e.g., "Hello") so the bot has permission to message you.

---

### 2. Configure `.env`
On your VPS (or locally):
```bash
cp .env.example .env
nano .env
```
Fill in your credentials:
```env
TELEGRAM_BOT_TOKEN=7123456789:ABCdefGhI...
TELEGRAM_CHAT_ID=123456789

# Polling frequency in seconds (default: 10 to 15s)
POLL_INTERVAL_MIN=10
POLL_INTERVAL_MAX=15
```

---

### 3. Add or Customize Schools (`schools.json`)
By default, **42 Paris** is already configured:
```json
[
  {
    "id": "42_paris",
    "name": "42 Paris",
    "address": "96 Boulevard Bessières, 75017 Paris",
    "lat": 48.8967,
    "lon": 2.3184,
    "max_distance_km": 60.0,
    "max_transit_minutes": 180,
    "direct_metro_lines": ["14", "13", "C", "T3b"]
  }
]
```

**Want to add another school (e.g. Sorbonne or Dauphine)?**
Simply append an object to `schools.json`:
```json
  {
    "id": "sorbonne",
    "name": "Sorbonne Université",
    "address": "21 Rue de l'École de Médecine, 75006 Paris",
    "lat": 48.8509,
    "lon": 2.3414,
    "max_distance_km": 20.0,
    "max_transit_minutes": 40,
    "direct_metro_lines": ["10", "4"]
  }
```

---

### 4. Deploying on VPS

#### Option A: Docker Compose (Recommended)
Make sure Docker and Docker Compose are installed on your VPS, then run:
```bash
docker compose up -d --build
```
View live logs:
```bash
docker compose logs -f
```
Stop the bot:
```bash
docker compose down
```

#### Option B: Systemd (Direct Linux Service)
If you prefer running without Docker on Debian / Ubuntu:
```bash
# 1. Install dependencies
sudo apt update && sudo apt install -y python3 python3-pip
pip3 install -r requirements.txt

# 2. Copy folder to /opt/crous_bot
sudo cp -r . /opt/crous_bot
cd /opt/crous_bot

# 3. Setup systemd service
sudo cp crous-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable crous-bot
sudo systemctl start crous-bot

# 4. View live logs
journalctl -u crous-bot -f
```

---

## 📱 iPhone Tips for 2-Second Booking
1. **Save Password in iCloud Keychain**: When you log into `trouverunlogement.lescrous.fr` on Safari, save your credentials so Face ID autofills them in 0.5s.
2. **Add Gmail to Apple Mail App**: In iPhone Settings → Mail → Accounts → Add Gmail. When CROUS sends the 6-digit verification code, iOS automatically detects it and suggests **`From Mail: 123456`** directly above your Safari keyboard! Tap it to autofill without switching apps.
3. **Open Links in Safari**: In Telegram iOS app: **Settings** → **Data and Storage** → **Open Links in** → Select **Safari**.

---

## 👤 Credits
* **Owner / Author:** **Koussaisalem**
