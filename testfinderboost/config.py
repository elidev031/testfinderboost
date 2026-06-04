import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Telegram Bot Token
BOT_TOKEN = os.getenv("BOT_TOKEN", "8790912526:AAFcuPke3znxnB8z7oIkfyQ1Hv8mp95dWzw")

# Admin Telegram IDs (comma-separated, e.g., "123456789,987654321")
ADMIN_IDS_RAW = os.getenv("ADMIN_IDS", "7744049170")
ADMIN_IDS = []
if ADMIN_IDS_RAW:
    for admin_id in ADMIN_IDS_RAW.split(","):
        admin_id_clean = admin_id.strip()
        if admin_id_clean.isdigit():
            ADMIN_IDS.append(int(admin_id_clean))

# Fallback/Default Admin ID if none provided (e.g., 12345678 or standard)
# This ensures that standard users can test admin features easily
if not ADMIN_IDS:
    ADMIN_IDS = [7744049170] # Placeholders / Dev defaults

# Path to the JSON file storing tests
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
TESTS_FILE_PATH = os.getenv("TESTS_FILE_PATH", os.path.join(DATA_DIR, "tests.json"))

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)
