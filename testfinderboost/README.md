# Test Finder Bot 🚀

The **Test Finder Bot** is a production-ready, highly optimized Telegram bot written in Python using **aiogram 3.x** and **rapidfuzz** for ultra-fast, intelligent, and noise-tolerant search queries. It carries around 50 pre-populated test questions in three languages (**English, Uzbek, and Russian**) and lets users find correct answers instantly by submitting full or partial questions, key terms, or even misspelled sentences.

---

## ✨ Features

- **⚡ Layered Intelligent Search Engine**:
  1. **Exact Keyword Match**: Checks user query against specific pre-registered keywords (Score: 100%).
  2. **Substring Match**: Succeeds if the query string lies fully inside a question, or vice-versa (Score: 95%).
  3. **Fuzzy String Match (`rapidfuzz`)**: Matches complex sentence variations or misspelled words (e.g., *monaliza*, *capitla*) returning high-likelihood records based on token/lexicon token similarity. This guarantees robust error-tolerance!
- **🌐 Multolingual Support**: Expert answering coverage for English, Uzbek, and Russian language test questions out of the box.
- **🛠️ Self-Contained Admin Console**: Fully integrated state machines (using aiogram FSM Context) that allow configured admins to:
  - Add new tests directly from Telegram.
  - Edit existing test fields (Question, Answer, Keywords).
  - Delete items.
  - View real-time database metrics & statistics.
- **💾 JSON Persistence File**: Compact storage within `/data/tests.json`, resilient against random schema crashes or corrupt reads.
- **📝 Clean Architecture**: Pure asynchronous loop, fully typed declarations, layered division of labor (models, keyboards, filters, states).

---

## 📂 Project Directory Structure

```text
project/
├── bot.py                # Main bot initializer & runner
├── config.py             # Parses token, admin list, and database paths
├── handlers/
│   ├── __init__.py
│   ├── admin.py          # Admin commands, callbacks, and FSM management
│   └── user.py           # Standard user queries, help menus, and search logic
├── keyboards/
│   ├── __init__.py
│   ├── reply.py          # Admin panel & operation cancelling replies
│   └── inline.py         # Confirmation dials & interactive field editors
├── data/
│   └── tests.json        # Pre-seeded JSON storage of 50 tests
├── utils/
│   ├── __init__.py
│   └── search.py         # Substring similarity match & rapidfuzz calculations
├── requirements.txt      # Holds module dependencies
└── README.md             # Guide documentation
```

---

## 🚀 Speedrun: running the Bot

### 1. Prerequisites
- **Python 3.12+** must be active.
- Create a virtual environment (recommended):
  ```bash
  python -m venv venv
  source venv/bin/activate  # On Windows: venv\Scripts\activate
  ```

### 2. Installations
Run the local packaging installer:
```bash
pip install -r requirements.txt
```

### 3. Key Variables Setup
Configure your credentials in a newly created `.env` file in the root directory:
```env
BOT_TOKEN="YOUR_TELEGRAM_BOT_TOKEN_HERE"
ADMIN_IDS="123456789,987654321"
```
*(Tip: Separate multiple admin Telegram numeric IDs using a plain comma as shown.)*

### 4. Running the code
Startup your bot engine:
```bash
python bot.py
```

---

## 🤖 Standard Commands list

- `/start` - Launches the bot dialogue and explains core instructions.
- `/help` - Prints deep tips on searching, keyword formatting, and languages.
- `/stats` - Displays total counts of cached question/answer worksheets.
- `/admin` - Enters the Admin Command Console *(Restricted strictly to the Telegram IDs outlined in `.env`)*.

---

## ⚡ Built and Crafted with Care

This bot uses full asynchronous standard patterns for low latency, zero-delay thread loops, and scales perfectly to handle multiple users in parallel.
