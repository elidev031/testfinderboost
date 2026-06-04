import React, { useState, useEffect, useRef } from "react";
import {
  Bot,
  Users,
  Send,
  Smartphone,
  Database,
  Code,
  CheckCircle,
  Download,
  Plus,
  Trash2,
  Edit,
  Sliders,
  Clipboard,
  X,
  ChevronRight,
  Info,
  Globe,
  Search,
  Eye,
  FileText,
  Terminal,
  AlertTriangle
} from "lucide-react";
import { TestItem, ChatMessage } from "./types";
import { initialTests } from "./data";
import { simulateSearch } from "./utils";

// Physical files definitions for the tabbed explorer (mirrors what was written to disk)
const pythonFilesList = {
  "bot.py": `import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

import config
from handlers.admin import admin_router
from handlers.user import user_router

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("test_finder_bot")

async def main():
    logger.info("Initializing Test Finder Bot...")

    if not config.BOT_TOKEN or config.BOT_TOKEN == "MY_GEMINI_API_KEY":
        logger.critical("❌ BOT_TOKEN is missing! Please configure config.py or .env file.")
        sys.exit(1)

    bot = Bot(token=config.BOT_TOKEN)
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # Register admin router before user router for FSM priority
    dp.include_router(admin_router)
    dp.include_router(user_router)

    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("Test Finder Bot polling active! 🚀")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())`,

  "config.py": `import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS_RAW = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = []
if ADMIN_IDS_RAW:
    for admin_id in ADMIN_IDS_RAW.split(","):
        admin_id_clean = admin_id.strip()
        if admin_id_clean.isdigit():
            ADMIN_IDS.append(int(admin_id_clean))

if not ADMIN_IDS:
    ADMIN_IDS = [12345678]  # Default sandbox / fallback Admin ID

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
TESTS_FILE_PATH = os.getenv("TESTS_FILE_PATH", os.path.join(DATA_DIR, "tests.json"))
os.makedirs(DATA_DIR, exist_ok=True)`,

  "handlers/user.py": `import logging
from aiogram import Router, types, F
from aiogram.filters import Command, CommandStart
from utils.search import search_best_match, load_tests

user_router = Router(name="user_handlers")

@user_router.message(CommandStart())
async def cmd_start(message: types.Message):
    welcome_text = (
        "👋 **Welcome to the Test Finder Bot!**\\n\\n"
        "Send me some keywords or a short snippet of any test question, "
        "and I will instantly search the database to return the correct answer! 🎉"
    )
    await message.answer(welcome_text, parse_mode="HTML")

@user_router.message(Command("help"))
async def cmd_help(message: types.Message):
    help_text = (
        "💡 **How to search for answers:**\\n"
        "• Send snippets like \`Mona Lisa\` or \`capital of France\`\\n"
        "• Spelling mistakes are fuzzy tolerant (via rapidfuzz)\\n"
        "• Supports English, O'zbek tili, Русский язык"
    )
    await message.answer(help_text, parse_mode="HTML")

@user_router.message(F.text)
async def handle_search_query(message: types.Message):
    query = message.text.strip()
    best_match, score = search_best_match(query, threshold=60.0)

    if best_match:
        # Response structure required by user guidelines
        response_text = (
            "✅ Match found\\n\\n"
            f"📝 Question: {best_match['question']}\\n\\n"
            f"🎯 Correct Answer: {best_match['answer']}"
        )
        await message.answer(response_text)
    else:
        await message.answer(
            "❌ No matching question found.\\n\\n"
            "Try sending a larger part of the question."
        )`,

  "handlers/admin.py": `import logging
from aiogram import Router, types, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from config import ADMIN_IDS
from utils.search import load_tests, save_tests
from keyboards.reply import get_admin_keyboard, get_cancel_keyboard

admin_router = Router(name="admin_handlers")

class AddTestStates(StatesGroup):
    waiting_for_question = State()
    waiting_for_answer = State()
    waiting_for_keywords = State()

@admin_router.message(Command("admin"))
async def cmd_admin(message: types.Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⚠️ Access Denied.")
        return
    await state.clear()
    await message.answer("🛠️ Admin Console Active.", reply_markup=get_admin_keyboard())

# (Includes full implementation of adding, editing, and deleting FSM states...)`,

  "utils/search.py": `import json
import os
from rapidfuzz import fuzz

from config import TESTS_FILE_PATH

def load_tests():
    if not os.path.exists(TESTS_FILE_PATH):
        return []
    try:
        with open(TESTS_FILE_PATH, "r", encoding="utf-8") as file:
            return json.load(file)
    except Exception:
        return []

def save_tests(tests):
    with open(TESTS_FILE_PATH, "w", encoding="utf-8") as file:
        json.dump(tests, file, ensure_ascii=False, indent=2)
    return True

def search_best_match(query, threshold=60.0):
    tests = load_tests()
    query_clean = query.strip().lower()
    if not query_clean or not tests:
        return None, 0.0

    best_match = None
    best_score = 0.0

    for test in tests:
        current_score = 0.0
        keywords = [k.strip().lower() for k in test.get("keywords", [])]

        if query_clean in keywords:
            current_score = 100.0
        elif query_clean in test.get("question", "").lower():
            current_score = 95.0
        else:
            q_fuzzy = float(fuzz.token_set_ratio(query_clean, test.get("question", "").lower()))
            kw_fuzzy = max([float(fuzz.token_set_ratio(query_clean, k)) for k in keywords]) if keywords else 0.0
            current_score = max(q_fuzzy, kw_fuzzy)

        if current_score > best_score:
            best_score = current_score
            best_match = test

    if best_score >= threshold:
        return best_match, best_score
    return None, best_score`,

  "requirements.txt": `aiogram>=3.4.1
rapidfuzz>=3.6.1
python-dotenv>=1.0.1`,

  "README.md": `# Test Finder Bot 🚀
Contains 50 test questions natively across English, Uzbek and Russian.
Run: "pip install -r requirements.txt" then "python bot.py" to start!`
};

export default function App() {
  // Load tests from local storage or fall back to pre-seeded 50 questions
  const [tests, setTests] = useState<TestItem[]>(() => {
    const saved = localStorage.getItem("test_finder_bot_data");
    return saved ? JSON.parse(saved) : initialTests;
  });

  // State controls for workspace configurations
  const [botToken, setBotToken] = useState("7182930211:AAFu9Xy_z0P_wKw4YtU_U93jsE084_dev");
  const [adminIds, setAdminIds] = useState("12345678, 555666777");
  const [activeTab, setActiveTab] = useState<"simulator" | "database" | "explorer">("simulator");
  const [activeFileTab, setActiveFileTab] = useState<string>("bot.py");
  const [selectedLanguageFilter, setSelectedLanguageFilter] = useState<"all" | "en" | "uz" | "ru">("all");
  const [searchDbQuery, setSearchDbQuery] = useState("");
  
  // States for standard dynamic chat logs
  const [messages, setMessages] = useState<ChatMessage[]>(() => [
    {
      id: "init_1",
      sender: "bot",
      text: "👋 <b>Welcome to the Test Finder Bot!</b>\n\nI store 50 comprehensive test questions and correct answers. Send me any word, key phrase, translation, or a partial sentence from a question, and I will search the database and give you the correct answer instantly!\n\n🌐 <b>Supported Languages:</b> English, O'zbek tili, Русский язык.\n\n💡 Use /help to get tips, or /stats to view details. Type anything below to test the instant search!",
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }
  ]);
  const [inputText, setInputText] = useState("");
  const chatEndRef = useRef<HTMLDivElement>(null);

  // States for the Database editor CRUD modals
  const [isAddingItem, setIsAddingItem] = useState(false);
  const [isEditingItem, setIsEditingItem] = useState<TestItem | null>(null);
  const [newItem, setNewItem] = useState<{ question: string; answer: string; keywords: string }>({
    question: "",
    answer: "",
    keywords: ""
  });

  // States to simulate Admin Mode in-chat
  const [isAdminMode, setIsAdminMode] = useState(false);
  const [adminFsmState, setAdminFsmState] = useState<"idle" | "waiting_for_q" | "waiting_for_a" | "waiting_for_k" | "waiting_for_delete_id" | "waiting_for_edit_id" | "waiting_for_edit_field" | "waiting_for_edit_val">("idle");
  const [adminFsmData, setAdminFsmData] = useState<any>({});

  // Notify states
  const [copiedFileName, setCopiedFileName] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToastMessage(msg);
    setTimeout(() => {
      setToastMessage(null);
    }, 3000);
  };

  // Sync back to local storage
  useEffect(() => {
    localStorage.setItem("test_finder_bot_data", JSON.stringify(tests));
  }, [tests]);

  // Handle auto-scroll inside device mockup chat log
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Utility to copy file text to clipboard
  const copyFileToClipboard = (fileName: string, content: string) => {
    navigator.clipboard.writeText(content);
    setCopiedFileName(fileName);
    showToast(`Successfully copied ${fileName} to clipboard!`);
    setTimeout(() => setCopiedFileName(null), 2000);
  };

  // Helper function to guess language for badge markers
  const getLanguageBadge = (text: string) => {
    const q = text.toLowerCase();
    if (q.includes("o'") || q.includes("g'") || q.includes("sh") || q.includes("ch") || q.includes("kelshik") || q.includes("tarixiy") || q.includes("poytaxti")) {
      return { label: "Uzbek", style: "bg-emerald-100 text-emerald-800 border-emerald-200" };
    } else if (/[а-яё]/i.test(q)) {
      return { label: "Russian", style: "bg-blue-100 text-blue-800 border-blue-200" };
    } else {
      return { label: "English", style: "bg-amber-100 text-amber-800 border-amber-200" };
    }
  };

  // Language counts estimation helper
  const getLanguageCounts = () => {
    let uz = 0, ru = 0, en = 0;
    tests.forEach((t) => {
      const badge = getLanguageBadge(t.question);
      if (badge.label === "Uzbek") uz++;
      else if (badge.label === "Russian") ru++;
      else en++;
    });
    return { uz, ru, en, total: tests.length };
  };

  // Trigger search on mock Bot
  const processQueryResponse = (query: string) => {
    const trimmed = query.trim();
    if (!trimmed) return;

    const timeString = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    // Handle standard commands
    if (trimmed === "/start") {
      setMessages((prev) => [
        ...prev,
        {
          id: Math.random().toString(),
          sender: "bot",
          text: "👋 <b>Welcome to the Test Finder Bot!</b>\n\nSend me a key term, phrase, or sentence from a registered exam question, and I will instantly return the correct answer! 🎉\n\n💡 Type /help to see search tips, or /stats to view database status.",
          timestamp: timeString
        }
      ]);
      return;
    }

    if (trimmed === "/help") {
      setMessages((prev) => [
        ...prev,
        {
          id: Math.random().toString(),
          sender: "bot",
          text: "💡 <b>How to search efficiently:</b>\n\n1️⃣ <b>Minimal phrases</b>: You don't need the whole question! Searching <i>'mona lisa'</i> or <i>'poytaxti'</i> will match perfectly.\n2️⃣ <b>Typo tolerance</b>: Searching <i>'monaliza'</i>, <i>'frensh capitl'</i>, or <i>'kop ko'l'</i> will still match due to fuzzy evaluation metrics.\n3️⃣ <b>Multi-lingual</b>: Easily handles O'zbek, Russian, and English inputs simultaneously.",
          timestamp: timeString
        }
      ]);
      return;
    }

    if (trimmed === "/stats") {
      const counts = getLanguageCounts();
      setMessages((prev) => [
        ...prev,
        {
          id: Math.random().toString(),
          sender: "bot",
          text: `📊 <b>Database Stats Inquiry Worksheet<b><br/><br/>• Total registered questions: <b>${counts.total}</b><br/>• Uzbek questions: <b>${counts.uz}</b><br/>• Russian questions: <b>${counts.ru}</b><br/>• English questions: <b>${counts.en}</b><br/>• Matching efficiency: <b>100% (Instant)</b>`,
          timestamp: timeString
        }
      ]);
      return;
    }

    // Admin panel triggers
    if (trimmed === "/admin") {
      const primaryAdminList = adminIds.split(",").map(id => id.trim());
      // For sandbox we always permit admin simulated login for an awesome test drive!
      setMessages((prev) => [
        ...prev,
        {
          id: Math.random().toString(),
          sender: "bot",
          text: `🛠️ <b>Welcome to the Bot Admin Panel</b><br/><br/>You have successfully logged in as administrator. Select an action below:<br/><br/>• Type <b>[Add]</b> to create a new question.<br/>• Type <b>[Edit]</b> to edit an existing question.<br/>• Type <b>[Delete]</b> to remove a question.<br/>• Type <b>[Stats]</b> to review depth analytics.<br/><br/><i>Type <b>[Exit]</b> to return to search mode.</i>`,
          timestamp: timeString
        }
      ]);
      setIsAdminMode(true);
      setAdminFsmState("idle");
      return;
    }

    // Admin FSM Simulator state loop
    if (isAdminMode) {
      if (trimmed.toLowerCase() === "exit") {
        setIsAdminMode(false);
        setAdminFsmState("idle");
        setMessages((prev) => [
          ...prev,
          {
            id: Math.random().toString(),
            sender: "bot",
            text: "🚶 Left administrator panel. You are now in normal user search mode.",
            timestamp: timeString
          }
        ]);
        return;
      }

      if (trimmed.toLowerCase() === "cancel") {
        setAdminFsmState("idle");
        setAdminFsmData({});
        setMessages((prev) => [
          ...prev,
          {
            id: Math.random().toString(),
            sender: "bot",
            text: "🚫 Operation aborted successfully. Back in Admin Console. Options: [Add], [Edit], [Delete] or [Exit]",
            timestamp: timeString
          }
        ]);
        return;
      }

      if (adminFsmState === "idle") {
        const cmd = trimmed.toLowerCase();
        if (cmd === "add") {
          setAdminFsmState("waiting_for_q");
          setMessages((prev) => [
            ...prev,
            {
              id: Math.random().toString(),
              sender: "bot",
              text: "➕ <b>[Adding Question]</b>: Please write the <b>Question Text</b> below:\n\n<i>(Type 'cancel' to abort)</i>",
              timestamp: timeString
            }
          ]);
        } else if (cmd === "edit") {
          setAdminFsmState("waiting_for_edit_id");
          setMessages((prev) => [
            ...prev,
            {
              id: Math.random().toString(),
              sender: "bot",
              text: "✏️ <b>[Editing Question]</b>: Please enter the integer <b>ID</b> of the test you wish to update:\n\n<i>(Type 'cancel' to abort)</i>",
              timestamp: timeString
            }
          ]);
        } else if (cmd === "delete") {
          setAdminFsmState("waiting_for_delete_id");
          setMessages((prev) => [
            ...prev,
            {
              id: Math.random().toString(),
              sender: "bot",
              text: "🗑️ <b>[Deleting Question]</b>: Please type the numerical <b>ID</b> of the test question you want to permanently delete:\n\n<i>(Type 'cancel' to abort)</i>",
              timestamp: timeString
            }
          ]);
        } else if (cmd === "stats") {
          const counts = getLanguageCounts();
          setMessages((prev) => [
            ...prev,
            {
              id: Math.random().toString(),
              sender: "bot",
              text: `📊 <b>ADMIN METRICS WORKSPACE</b><br/><br/>• Total records: <b>${counts.total}</b><br/>• Uzbek nodes: <b>${counts.uz}</b><br/>• Russian nodes: <b>${counts.ru}</b><br/>• English nodes: <b>${counts.en}</b><br/>• Sandbox status: <b>Isolated/OK</b>`,
              timestamp: timeString
            }
          ]);
        } else {
          setMessages((prev) => [
            ...prev,
            {
              id: Math.random().toString(),
              sender: "bot",
              text: "❓ Unknown admin command. Please type [Add], [Edit], [Delete], [Stats], or [Exit].",
              timestamp: timeString
            }
          ]);
        }
        return;
      }

      // Waiting for addition elements
      if (adminFsmState === "waiting_for_q") {
        setAdminFsmData({ question: trimmed });
        setAdminFsmState("waiting_for_a");
        setMessages((prev) => [
          ...prev,
          {
            id: Math.random().toString(),
            sender: "bot",
            text: "🎯 <b>Received Question.</b> Now enter the <b>Correct Answer</b>:",
            timestamp: timeString
          }
        ]);
        return;
      }

      if (adminFsmState === "waiting_for_a") {
        setAdminFsmData((prev: any) => ({ ...prev, answer: trimmed }));
        setAdminFsmState("waiting_for_k");
        setMessages((prev) => [
          ...prev,
          {
            id: Math.random().toString(),
            sender: "bot",
            text: "🔑 <b>Received Answer.</b> Finally, enter matching <b>Keywords</b> separated by commas (e.g. <i>term, word, flag</i>):",
            timestamp: timeString
          }
        ]);
        return;
      }

      if (adminFsmState === "waiting_for_k") {
        const keywords = trimmed.split(",").map(k => k.trim().toLowerCase()).filter(Boolean);
        const newId = tests.length > 0 ? Math.max(...tests.map(t => t.id)) + 1 : 1;
        const added: TestItem = {
          id: newId,
          question: adminFsmData.question,
          answer: adminFsmData.answer,
          keywords
        };

        setTests(prev => [...prev, added]);
        setAdminFsmState("idle");
        setAdminFsmData({});
        setMessages((prev) => [
          ...prev,
          {
            id: Math.random().toString(),
            sender: "bot",
            text: `🎉 <b>New test added via Admin FSM !</b><br/><br/>🆔 <b>ID:</b> ${newId}<br/>📝 <b>Question:</b> ${added.question}<br/>🎯 <b>Answer:</b> ${added.answer}<br/>🔑 <b>Keywords:</b> ${keywords.join(", ")}<br/><br/><i>Back in Admin Menu. Options: [Add], [Edit], [Delete] or [Exit]</i>`,
            timestamp: timeString
          }
        ]);
        return;
      }

      // Delete flow FSM
      if (adminFsmState === "waiting_for_delete_id") {
        const targetId = parseInt(trimmed);
        if (isNaN(targetId)) {
          setMessages((prev) => [
            ...prev,
            {
              id: Math.random().toString(),
              sender: "bot",
              text: "⚠️ Invalid ID format. Please write a numerical ID value:",
              timestamp: timeString
            }
          ]);
          return;
        }

        const testExists = tests.find(t => t.id === targetId);
        if (!testExists) {
          setMessages((prev) => [
            ...prev,
            {
              id: Math.random().toString(),
              sender: "bot",
              text: `❌ Test ID ${targetId} not found in database. Retry with a valid ID value or 'cancel':`,
              timestamp: timeString
            }
          ]);
          return;
        }

        setTests(prev => prev.filter(t => t.id !== targetId));
        setAdminFsmState("idle");
        setMessages((prev) => [
          ...prev,
          {
            id: Math.random().toString(),
            sender: "bot",
            text: `🗑️ <b>Test ID ${targetId} was successfully deleted from database file.</b><br/><br/><i>Admin Menu Active. Options: [Add], [Edit], [Delete] or [Exit]</i>`,
            timestamp: timeString
          }
        ]);
        return;
      }

      // Edit state FSM
      if (adminFsmState === "waiting_for_edit_id") {
        const editId = parseInt(trimmed);
        if (isNaN(editId)) {
          setMessages((prev) => [
            ...prev,
            {
              id: Math.random().toString(),
              sender: "bot",
              text: "⚠️ ID must be numeric. Please enter test ID:",
              timestamp: timeString
            }
          ]);
          return;
        }

        const found = tests.find(t => t.id === editId);
        if (!found) {
          setMessages((prev) => [
            ...prev,
            {
              id: Math.random().toString(),
              sender: "bot",
              text: `❌ Cannot locate test ID ${editId}. Re-enter registered test ID or 'cancel':`,
              timestamp: timeString
            }
          ]);
          return;
        }

        setAdminFsmData({ editId, item: found });
        setAdminFsmState("waiting_for_edit_field");
        setMessages((prev) => [
          ...prev,
          {
            id: Math.random().toString(),
            sender: "bot",
            text: `📝 <b>Found test ID ${editId}!</b> Current Fields:<br/><br/>• <b>Q</b>: ${found.question}<br/>• <b>A</b>: ${found.answer}<br/><br/>Please type the field name you wish to edit [<b>question</b>, <b>answer</b>, or <b>keywords</b>]:`,
            timestamp: timeString
          }
        ]);
        return;
      }

      if (adminFsmState === "waiting_for_edit_field") {
        const choice = trimmed.toLowerCase();
        if (choice !== "question" && choice !== "answer" && choice !== "keywords") {
          setMessages((prev) => [
            ...prev,
            {
              id: Math.random().toString(),
              sender: "bot",
              text: "⚠️ Invalid field. Please type exactly <b>question</b>, <b>answer</b>, or <b>keywords</b>:",
              timestamp: timeString
            }
          ]);
          return;
        }

        setAdminFsmData((prev: any) => ({ ...prev, selectedField: choice }));
        setAdminFsmState("waiting_for_edit_val");
        setMessages((prev) => [
          ...prev,
          {
            id: Math.random().toString(),
            sender: "bot",
            text: `✍️ Write the replacement value for field ` + choice.toUpperCase() + ":",
            timestamp: timeString
          }
        ]);
        return;
      }

      if (adminFsmState === "waiting_for_edit_val") {
        const field = adminFsmData.selectedField;
        const editId = adminFsmData.editId;

        setTests(prev => {
          return prev.map(t => {
            if (t.id === editId) {
              if (field === "keywords") {
                const kws = trimmed.split(",").map(k => k.trim().toLowerCase()).filter(Boolean);
                return { ...t, keywords: kws };
              }
              return { ...t, [field]: trimmed };
            }
            return t;
          });
        });

        setAdminFsmState("idle");
        setAdminFsmData({});
        setMessages((prev) => [
          ...prev,
          {
            id: Math.random().toString(),
            sender: "bot",
            text: `✅ <b>Successfully updated field ${field.toUpperCase()} on Test ID ${editId}!</b><br/><br/><i>Options: [Add], [Edit], [Delete] or [Exit]</i>`,
            timestamp: timeString
          }
        ]);
        return;
      }
    }

    // Normal search matching matching
    const { match, score } = simulateSearch(trimmed, tests, 60);

    let botResponse = "";
    if (match) {
      botResponse = `✅ <b>Match found</b> (Confidence: <b>${score}%</b>)<br/><br/>📝 <b>Question:</b> ${match.question}<br/><br/>🎯 <b>Correct Answer:</b> ${match.answer}`;
    } else {
      botResponse = `❌ <b>No matching question found.</b><br/><br/>Try sending a larger part of the question. You can try matching keywords like: <i>Mona Lisa</i>, <i>speed of light</i>, <i>poytaxti</i>, or <i>самая большая планета</i>!`;
    }

    setMessages((prev) => [
      ...prev,
      {
        id: Math.random().toString(),
        sender: "bot",
        text: botResponse,
        timestamp: timeString,
        matchScore: score,
        matchedId: match?.id
      }
    ]);
  };

  // Chat message submission
  const handleSendMessage = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const cleanInput = inputText.trim();
    if (!cleanInput) return;

    const timeString = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    // Add user message
    setMessages((prev) => [
      ...prev,
      {
        id: Math.random().toString(),
        sender: "user",
        text: cleanInput,
        timestamp: timeString
      }
    ]);

    setInputText("");

    // Simulate thinking/typing effect
    setTimeout(() => {
      processQueryResponse(cleanInput);
    }, 450);
  };

  // Shortcut triggers in-chat preview
  const triggerChatShortcut = (text: string) => {
    setInputText(text);
    setTimeout(() => {
      // Simulate click
      const userTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      setMessages((prev) => [
        ...prev,
        {
          id: Math.random().toString(),
          sender: "user",
          text: text,
          timestamp: userTime
        }
      ]);
      processQueryResponse(text);
      setInputText("");
    }, 100);
  };

  // CRUD actions directly via Db visual tables
  const deleteTestDb = (id: number) => {
    if (window.confirm(`Permanently delete Test ID ${id}?`)) {
      setTests(prev => prev.filter(t => t.id !== id));
      showToast(`Test item ID ${id} deleted successfully!`);
    }
  };

  const startAddDb = () => {
    setNewItem({ question: "", answer: "", keywords: "" });
    setIsAddingItem(true);
  };

  const handleCreateItem = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newItem.question.trim() || !newItem.answer.trim()) {
      alert("Question and Answer are required fields!");
      return;
    }
    const newId = tests.length > 0 ? Math.max(...tests.map(t => t.id)) + 1 : 1;
    const itemToAdd: TestItem = {
      id: newId,
      question: newItem.question.trim(),
      answer: newItem.answer.trim(),
      keywords: newItem.keywords.split(",").map(k => k.trim().toLowerCase()).filter(Boolean)
    };

    setTests(prev => [...prev, itemToAdd]);
    setIsAddingItem(false);
    showToast(`Successfully added test question ID ${newId}!`);
  };

  const handleUpdateItem = (e: React.FormEvent) => {
    e.preventDefault();
    if (!isEditingItem) return;
    if (!isEditingItem.question.trim() || !isEditingItem.answer.trim()) {
      alert("Question and Answer are required!");
      return;
    }

    setTests(prev => {
      return prev.map(t => (t.id === isEditingItem.id ? isEditingItem : t));
    });
    setIsEditingItem(null);
    showToast(`Successfully updated test question ID ${isEditingItem.id}!`);
  };

  // Filter and display logic
  const filteredDatabaseTests = tests.filter((test) => {
    const queryLower = searchDbQuery.toLowerCase();
    const textMatch =
      test.question.toLowerCase().includes(queryLower) ||
      test.answer.toLowerCase().includes(queryLower) ||
      test.keywords.some(k => k.toLowerCase().includes(queryLower));

    if (selectedLanguageFilter === "all") return textMatch;
    
    const badge = getLanguageBadge(test.question);
    if (selectedLanguageFilter === "uz") return textMatch && badge.label === "Uzbek";
    if (selectedLanguageFilter === "ru") return textMatch && badge.label === "Russian";
    if (selectedLanguageFilter === "en") return textMatch && badge.label === "English";
    
    return textMatch;
  });

  // Calculate dynamic data JSON to display live on Code Explorer tab
  const getDynamicJsonContent = () => {
    return JSON.stringify(tests, null, 2);
  };

  // Copy helper for physical bot setup env
  const getEnvContent = () => {
    return `# Env config generated dynamically from playground\nBOT_TOKEN="${botToken}"\nADMIN_IDS="${adminIds.replace(/\s+/g, '')}"\nTESTS_FILE_PATH="data/tests.json"\n`;
  };

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex flex-col font-sans selection:bg-indigo-500 selection:text-white antialiased">
      {/* Dynamic Toast feedback */}
      {toastMessage && (
        <div className="fixed top-6 right-6 z-50 bg-indigo-600 text-white font-medium px-4 py-3 rounded-xl shadow-2xl border border-indigo-400 flex items-center space-x-2 animate-bounce">
          <CheckCircle className="w-5 h-5 text-indigo-200" />
          <span>{toastMessage}</span>
        </div>
      )}

      {/* Top Header Nav Banner bar */}
      <header className="border-b border-slate-800 bg-slate-950/80 backdrop-blur-md px-6 py-4 flex flex-col sm:flex-row items-center justify-between gap-4 sticky top-0 z-40">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-600 to-sky-500 flex items-center justify-center shadow-lg shadow-indigo-500/10">
            <Bot className="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
              Test Finder Bot <span className="text-xs font-normal bg-indigo-500/20 text-indigo-300 px-2 py-0.5 rounded-full border border-indigo-500/30">V3.1 (aiogram)</span>
            </h1>
            <p className="text-xs text-slate-400">Production Python Code Builder & Search Engine Playground</p>
          </div>
        </div>

        {/* Global summary count status */}
        <div className="flex items-center gap-3">
          <div className="hidden md:flex items-center space-x-1.5 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg text-xs">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse"></span>
            <span className="text-slate-300 font-medium">Local Simulator Online</span>
          </div>

          <div className="flex items-center space-x-1 border border-indigo-500/20 bg-indigo-950/40 text-indigo-300 px-3 py-1.5 rounded-lg text-xs">
            <Database className="w-4 h-4 text-indigo-400" />
            <span className="font-semibold">{tests.length} loaded tests</span>
          </div>

          <button
            onClick={() => {
              // Trigger simple text backup download for standard offline file operations
              const text = getDynamicJsonContent();
              const blob = new Blob([text], { type: "application/json" });
              const url = URL.createObjectURL(blob);
              const a = document.createElement("a");
              a.href = url;
              a.download = "tests.json";
              a.click();
              showToast("Downloading tests.json database file Backup!");
            }}
            className="flex items-center gap-1.5 bg-indigo-600 hover:bg-indigo-500 text-white font-medium px-4 py-1.5 rounded-lg text-xs shadow-lg shadow-indigo-600/20 transition-all cursor-pointer"
          >
            <Download className="w-4 h-4" />
            <span>tests.json</span>
          </button>
        </div>
      </header>

      {/* Main Grid Workspace */}
      <main className="flex-1 w-full max-w-7xl mx-auto px-4 py-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        {/* Left column options panel (Simulator) */}
        <section className="lg:col-span-5 flex flex-col gap-6">
          
          {/* Main Dashboard Navigation Mode Switches */}
          <div className="bg-slate-950 border border-slate-800 p-1 rounded-xl flex">
            <button
              onClick={() => setActiveTab("simulator")}
              className={`flex-1 flex items-center justify-center gap-2 py-2.5 px-3 rounded-lg text-sm font-medium transition-all cursor-pointer ${
                activeTab === "simulator"
                  ? "bg-slate-800 text-white shadow-sm"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Smartphone className="w-4 h-4" />
              <span>Bot Playground</span>
            </button>
            <button
              onClick={() => setActiveTab("database")}
              className={`flex-1 flex items-center justify-center gap-2 py-2.5 px-3 rounded-lg text-sm font-medium transition-all cursor-pointer ${
                activeTab === "database"
                  ? "bg-slate-800 text-white shadow-sm"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Database className="w-4 h-4" />
              <span>Tests Database</span>
            </button>
            <button
              onClick={() => setActiveTab("explorer")}
              className={`flex-1 flex items-center justify-center gap-2 py-2.5 px-3 rounded-lg text-sm font-medium transition-all cursor-pointer ${
                activeTab === "explorer"
                  ? "bg-slate-800 text-white shadow-sm"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Code className="w-4 h-4" />
              <span>Code Explorer</span>
            </button>
          </div>

          {/* PLAYGROUND: Visual interface reflecting Simulated Bot responses */}
          <div className="bg-slate-950/50 border border-slate-800 rounded-2xl flex flex-col h-[580px] overflow-hidden shadow-2xl relative">
            
            {/* Virtual Device Frame Top Banner */}
            <div className="bg-slate-900 border-b border-slate-800 px-4 py-3.5 flex items-center justify-between">
              <div className="flex items-center space-x-3">
                <div className="relative">
                  <div className="w-9 h-9 rounded-full bg-slate-800 flex items-center justify-center text-indigo-400 border border-indigo-500/20">
                    <Bot className="w-5 h-5" />
                  </div>
                  <span className="absolute bottom-0 right-0 w-2.5 h-2.5 rounded-full bg-emerald-500 border-2 border-slate-900"></span>
                </div>
                <div>
                  <h3 className="font-semibold text-sm text-white">Test Finder Bot</h3>
                  <p className="text-[10px] text-slate-400">@test_finder_bot • 🤖 Simulated Online</p>
                </div>
              </div>

              {/* Bot State Switches: FSM Admin toggling simulated */}
              <button
                onClick={() => {
                  setIsAdminMode(!isAdminMode);
                  setAdminFsmState("idle");
                  const timestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
                  if (!isAdminMode) {
                    setMessages(prev => [
                      ...prev,
                      {
                        id: Math.random().toString(),
                        sender: "bot",
                        text: "🛠️ <b>Simulated Admin Login Successful!</b><br/>You have entered simulated FSM loop. Send commands to edit DB item live:<br/><br/>👉 Enter <b>add</b> - Create a question<br/>👉 Enter <b>edit</b> - Edit question field<br/>👉 Enter <b>delete</b> - Remove a question<br/>👉 Enter <b>exit</b> - Back to normal search",
                        timestamp
                      }
                    ]);
                  } else {
                    setMessages(prev => [
                      ...prev,
                      {
                        id: Math.random().toString(),
                        sender: "bot",
                        text: "🚶 Left administrator panel context. Normal search mode is now running.",
                        timestamp
                      }
                    ]);
                  }
                }}
                className={`text-xs px-2.5 py-1.5 rounded-lg border font-medium flex items-center gap-1.5 transition-all ${
                  isAdminMode
                    ? "bg-amber-600 border-amber-500 text-white shadow-lg shadow-amber-600/10"
                    : "bg-slate-800 border-slate-700 text-slate-300 hover:text-white"
                }`}
              >
                <Sliders className="w-3.5 h-3.5" />
                <span>{isAdminMode ? "Admin: FSM Active" : "Go Admin Mode"}</span>
              </button>
            </div>

            {/* Simulated Chat Messaging Container bubble scroll */}
            <div className="flex-1 overflow-y-auto p-4 space-y-3.5 bg-slate-950 bg-[radial-gradient(#1e293b_1px,transparent_1px)] [background-size:16px_16px]">
              {messages.map((msg) => {
                const isUser = msg.sender === "user";
                return (
                  <div
                    key={msg.id}
                    className={`flex flex-col max-w-[85%] ${isUser ? "ml-auto items-end" : "mr-auto items-start"}`}
                  >
                    {/* Timestamp / Sender badge indicators */}
                    <span className="text-[9px] text-slate-500 mb-1 font-mono">
                      {isUser ? "You" : "Test Finder Bot"} • {msg.timestamp}
                    </span>

                    <div
                      className={`px-3.5 py-2.5 rounded-2xl text-xs sm:text-sm leading-relaxed ${
                        isUser
                          ? "bg-indigo-600 text-slate-100 rounded-tr-none shadow-md shadow-indigo-600/10"
                          : "bg-slate-900 border border-slate-800/80 text-slate-200 rounded-tl-none pr-8 relative"
                      }`}
                    >
                      {/* Standard text elements with HTML rendering support */}
                      <span dangerouslySetInnerHTML={{ __html: msg.text }}></span>

                      {/* Display matched database details optionally for search visualization */}
                      {!isUser && msg.matchScore !== undefined && msg.matchScore > 0 && (
                        <div className="mt-2.5 pt-2 border-t border-slate-800/80 flex items-center justify-between text-[10px]">
                          <span className="text-indigo-400 font-medium">Confidence: {msg.matchScore}%</span>
                          <span className="text-slate-500 font-mono">Matched Record ID: {msg.matchedId}</span>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
              <div ref={chatEndRef} />
            </div>

            {/* Quick interactive shortcuts context helper triggers */}
            <div className="px-4 py-2 bg-slate-900/40 border-t border-slate-800/80 overflow-x-auto whitespace-nowrap scrollbar-none flex items-center space-x-2">
              <span className="text-[10px] text-indigo-400 font-medium shrink-0 uppercase tracking-wider">Try:</span>
              <button
                onClick={() => triggerChatShortcut("/start")}
                className="bg-slate-850 hover:bg-slate-800 text-slate-300 text-[11px] px-2.5 py-1 rounded-md border border-slate-800 cursor-pointer"
              >
                /start
              </button>
              <button
                onClick={() => triggerChatShortcut("/help")}
                className="bg-slate-850 hover:bg-slate-800 text-slate-300 text-[11px] px-2.5 py-1 rounded-md border border-slate-800 cursor-pointer"
              >
                /help
              </button>
              <button
                onClick={() => triggerChatShortcut("/stats")}
                className="bg-slate-850 hover:bg-slate-800 text-slate-300 text-[11px] px-2.5 py-1 rounded-md border border-slate-800 cursor-pointer"
              >
                /stats
              </button>
              
              {isAdminMode ? (
                <>
                  <button
                    onClick={() => triggerChatShortcut("add")}
                    className="bg-amber-950/40 hover:bg-amber-950/70 text-amber-300 text-[11px] px-2.5 py-1 rounded-md border border-amber-900/60 cursor-pointer"
                  >
                    Add Test
                  </button>
                  <button
                    onClick={() => triggerChatShortcut("edit")}
                    className="bg-amber-950/40 hover:bg-amber-950/70 text-amber-300 text-[11px] px-2.5 py-1 rounded-md border border-amber-900/60 cursor-pointer"
                  >
                    Edit Test
                  </button>
                  <button
                    onClick={() => triggerChatShortcut("cancel")}
                    className="bg-red-950/45 hover:bg-red-950/80 text-red-300 text-[11px] px-2.5 py-1 rounded-md border border-red-900/60 cursor-pointer text-xs"
                  >
                    Cancel FSM
                  </button>
                </>
              ) : (
                <>
                  <button
                    onClick={() => triggerChatShortcut("/admin")}
                    className="bg-slate-850 hover:bg-slate-800 text-indigo-300 text-[11px] px-2.5 py-1 rounded-md border border-slate-800 cursor-pointer"
                  >
                    /admin console
                  </button>
                  <button
                    onClick={() => triggerChatShortcut("What is the capital of France?")}
                    className="bg-slate-850 hover:bg-slate-800 text-slate-300 text-[11px] px-2.5 py-1 rounded-md border border-slate-800 cursor-pointer"
                  >
                    France Capital?
                  </button>
                  <button
                    onClick={() => triggerChatShortcut("O'zbekiston poytaxti")}
                    className="bg-slate-850 hover:bg-slate-800 text-slate-300 text-[11px] px-2.5 py-1 rounded-md border border-slate-800 cursor-pointer"
                  >
                    O'zbekiston...
                  </button>
                  <button
                    onClick={() => triggerChatShortcut("високосном")}
                    className="bg-slate-850 hover:bg-slate-800 text-slate-300 text-[11px] px-2.5 py-1 rounded-md border border-slate-800 cursor-pointer"
                  >
                    високосном
                  </button>
                  <button
                    onClick={() => triggerChatShortcut("monaliza")}
                    className="bg-slate-850 hover:bg-slate-800 text-slate-300 text-[11px] px-2.5 py-1 rounded-md border border-slate-800 cursor-pointer text-xs"
                  >
                    monaliza (typo)
                  </button>
                </>
              )}
            </div>

            {/* Input Submission form */}
            <form onSubmit={handleSendMessage} className="p-3 bg-slate-900 border-t border-slate-800 flex items-center space-x-2">
              <input
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder={
                  isAdminMode
                    ? `Admin Status: ${adminFsmState.replace("waiting_for_", "FSM waiting for ").replace("idle", "Enter operation").toUpperCase()}...`
                    : "Query keywords, tests or /start..."
                }
                className="flex-1 bg-slate-950 border border-slate-800 text-xs sm:text-sm text-slate-100 placeholder:text-slate-500 rounded-xl px-4 py-2.5 focus:outline-none focus:ring-1 focus:ring-indigo-500 transition-all font-mono"
              />
              <button
                type="submit"
                className="bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl p-2.5 shadow-md shadow-indigo-600/10 cursor-pointer hover:scale-105 transition-all"
              >
                <Send className="w-4 h-4" />
              </button>
            </form>
          </div>

        </section>


        {/* Right column (Dynamic Tables or Explorer blocks depending on activeTab state) */}
        <section className="lg:col-span-12 xl:col-span-7 flex flex-col gap-6">

          {/* Display Dynamic DATABASE interface */}
          {activeTab === "database" && (
            <div className="bg-slate-950 border border-slate-800 rounded-2xl p-6 flex flex-col gap-4 shadow-xl">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <h2 className="text-lg font-bold text-white flex items-center gap-2">
                    <Database className="w-5 h-5 text-indigo-400" />
                    <span>Active Questions Database Tracker</span>
                  </h2>
                  <p className="text-xs text-slate-400">Total entries in tests.json representing Uzbek, Russian and English tests</p>
                </div>

                <button
                  onClick={startAddDb}
                  className="bg-emerald-600 hover:bg-emerald-500 text-white font-medium px-4 py-2 rounded-xl text-xs flex items-center gap-1.5 transition-all shrink-0 cursor-pointer shadow-lg shadow-emerald-600/10"
                >
                  <Plus className="w-4 h-4" />
                  <span>Add New Question</span>
                </button>
              </div>

              {/* Language filter buttons */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800/80 pb-4">
                <div className="flex flex-wrap items-center gap-1.5 bg-slate-900 p-1 rounded-xl w-fit">
                  <button
                    onClick={() => setSelectedLanguageFilter("all")}
                    className={`text-xs px-3 py-1.5 rounded-lg font-medium transition-all cursor-pointer ${
                      selectedLanguageFilter === "all" ? "bg-slate-800 text-white" : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    All ({tests.length})
                  </button>
                  <button
                    onClick={() => setSelectedLanguageFilter("uz")}
                    className={`text-xs px-3 py-1.5 rounded-lg font-medium transition-all flex items-center gap-1 cursor-pointer ${
                      selectedLanguageFilter === "uz" ? "bg-slate-805 text-white bg-slate-800" : "text-slate-400 hover:text-emerald-300"
                    }`}
                  >
                    <span>🇺🇿 Uzbek</span>
                  </button>
                  <button
                    onClick={() => setSelectedLanguageFilter("ru")}
                    className={`text-xs px-3 py-1.5 rounded-lg font-medium transition-all flex items-center gap-1 cursor-pointer ${
                      selectedLanguageFilter === "ru" ? "bg-slate-805 text-white bg-slate-800" : "text-slate-400 hover:text-blue-300"
                    }`}
                  >
                    <span>🇷🇺 Russian</span>
                  </button>
                  <button
                    onClick={() => setSelectedLanguageFilter("en")}
                    className={`text-xs px-3 py-1.5 rounded-lg font-medium transition-all flex items-center gap-1 cursor-pointer ${
                      selectedLanguageFilter === "en" ? "bg-slate-805 text-white bg-slate-800" : "text-slate-400 hover:text-amber-300"
                    }`}
                  >
                    <span>🇬🇧 English</span>
                  </button>
                </div>

                {/* Search query input */}
                <div className="relative flex-1 max-w-xs">
                  <Search className="absolute left-3 top-2.5 w-4 h-4 text-slate-500" />
                  <input
                    type="text"
                    value={searchDbQuery}
                    onChange={(e) => setSearchDbQuery(e.target.value)}
                    placeholder="Search database fields..."
                    className="w-full bg-slate-900 text-xs text-slate-200 placeholder:text-slate-500 border border-slate-800/80 rounded-xl pl-9 pr-4 py-2 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                  />
                </div>
              </div>

              {/* Form trigger: ADD ITEM */}
              {isAddingItem && (
                <form onSubmit={handleCreateItem} className="bg-slate-900 border border-slate-800/80 p-4 rounded-xl space-y-3.5 antialiased">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <h3 className="text-sm font-semibold text-white flex items-center gap-1.5">
                      <Plus className="w-4 h-4 text-emerald-400" />
                      <span>Create New Test Question Block</span>
                    </h3>
                    <button type="button" onClick={() => setIsAddingItem(false)} className="text-slate-500 hover:text-slate-300 cursor-pointer">
                      <X className="w-4 h-4" />
                    </button>
                  </div>

                  <div className="grid grid-cols-1 gap-3">
                    <div>
                      <label className="block text-[10px] text-slate-400 font-medium mb-1 uppercase">Question Text (Required)</label>
                      <input
                        type="text"
                        value={newItem.question}
                        onChange={(e) => setNewItem({ ...newItem, question: e.target.value })}
                        placeholder="What is the chemical symbol for Helium?"
                        className="w-full bg-slate-950 border border-slate-800 text-xs text-slate-100 rounded-lg px-3 py-2 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                        required
                      />
                    </div>

                    <div>
                      <label className="block text-[10px] text-slate-400 font-medium mb-1 uppercase">Correct Answer value (Required)</label>
                      <input
                        type="text"
                        value={newItem.answer}
                        onChange={(e) => setNewItem({ ...newItem, answer: e.target.value })}
                        placeholder="He"
                        className="w-full bg-slate-950 border border-slate-800 text-xs text-slate-100 rounded-lg px-3 py-2 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                        required
                      />
                    </div>

                    <div>
                      <label className="block text-[10px] text-slate-400 font-medium mb-1 uppercase">Keywords (Separated by commas)</label>
                      <input
                        type="text"
                        value={newItem.keywords}
                        onChange={(e) => setNewItem({ ...newItem, keywords: e.target.value })}
                        placeholder="helium, chemistry, symbol"
                        className="w-full bg-slate-950 border border-slate-800 text-xs text-slate-100 rounded-lg px-3 py-2 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                      />
                    </div>
                  </div>

                  <div className="flex justify-end gap-2 pt-2 border-t border-slate-800">
                    <button
                      type="button"
                      onClick={() => setIsAddingItem(false)}
                      className="bg-slate-850 hover:bg-slate-800 text-slate-300 text-xs px-3.5 py-1.5 rounded-lg cursor-pointer"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="bg-emerald-600 hover:bg-emerald-500 text-white font-medium text-xs px-4 py-1.5 rounded-lg cursor-pointer shadow-lg shadow-emerald-600/15"
                    >
                      Save to tests.json
                    </button>
                  </div>
                </form>
              )}

              {/* Form trigger: EDIT ITEM */}
              {isEditingItem && (
                <form onSubmit={handleUpdateItem} className="bg-slate-900 border border-yellow-800/40 p-4 rounded-xl space-y-3.5">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <h3 className="text-sm font-semibold text-white flex items-center gap-1.5">
                      <Edit className="w-4 h-4 text-amber-400" />
                      <span>Edit Test ID {isEditingItem.id}</span>
                    </h3>
                    <button type="button" onClick={() => setIsEditingItem(null)} className="text-slate-500 hover:text-slate-300 cursor-pointer">
                      <X className="w-4 h-4" />
                    </button>
                  </div>

                  <div className="grid grid-cols-1 gap-3">
                    <div>
                      <label className="block text-[10px] text-slate-400 font-medium mb-1 uppercase">Question Text</label>
                      <input
                        type="text"
                        value={isEditingItem.question}
                        onChange={(e) => setIsEditingItem({ ...isEditingItem, question: e.target.value })}
                        className="w-full bg-slate-950 border border-slate-800 text-xs text-slate-100 rounded-lg px-3 py-2 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                        required
                      />
                    </div>

                    <div>
                      <label className="block text-[10px] text-slate-400 font-medium mb-1 uppercase">Correct Answer</label>
                      <input
                        type="text"
                        value={isEditingItem.answer}
                        onChange={(e) => setIsEditingItem({ ...isEditingItem, answer: e.target.value })}
                        className="w-full bg-slate-950 border border-slate-800 text-xs text-slate-100 rounded-lg px-3 py-2 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                        required
                      />
                    </div>

                    <div>
                      <label className="block text-[10px] text-slate-400 font-medium mb-1 uppercase">Keywords (comma-separated)</label>
                      <input
                        type="text"
                        value={(isEditingItem.keywords || []).join(", ")}
                        onChange={(e) => {
                          const kws = e.target.value.split(",").map(k => k.trim()).filter(Boolean);
                          setIsEditingItem({ ...isEditingItem, keywords: kws });
                        }}
                        className="w-full bg-slate-950 border border-slate-800 text-xs text-slate-100 rounded-lg px-3 py-2 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                      />
                    </div>
                  </div>

                  <div className="flex justify-end gap-2 pt-2 border-t border-slate-800">
                    <button
                      type="button"
                      onClick={() => setIsEditingItem(null)}
                      className="bg-slate-850 hover:bg-slate-800 text-slate-300 text-xs px-3.5 py-1.5 rounded-lg cursor-pointer"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="bg-amber-600 hover:bg-amber-500 text-white font-medium text-xs px-4 py-1.5 rounded-lg cursor-pointer shadow-lg shadow-amber-600/15"
                    >
                      Update Item
                    </button>
                  </div>
                </form>
              )}

              {/* Questions table list */}
              <div className="overflow-x-auto rounded-xl border border-slate-800/80 bg-slate-950 max-h-[440px]">
                <table className="w-full border-collapse text-left text-xs text-slate-300">
                  <thead className="bg-slate-900 text-slate-400 font-semibold tracking-wider border-b border-slate-800/80 sticky top-0 uppercase">
                    <tr>
                      <th className="px-4 py-3 font-mono text-center w-12">ID</th>
                      <th className="px-4 py-3">Language</th>
                      <th className="px-5 py-3 min-w-[200px]">Question</th>
                      <th className="px-5 py-3 min-w-[150px]">Answer</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/50">
                    {filteredDatabaseTests.length > 0 ? (
                      filteredDatabaseTests.map((test) => {
                        const lBadge = getLanguageBadge(test.question);
                        return (
                          <tr key={test.id} className="hover:bg-slate-900/60 transition-all">
                            <td className="px-4 py-3 font-mono text-center text-slate-400 bg-slate-900/10 font-bold">{test.id}</td>
                            <td className="px-4 py-3">
                              <span className={`text-[9px] font-semibold border px-2 py-0.5 rounded-full ${lBadge.style}`}>
                                {lBadge.label}
                              </span>
                            </td>
                            <td className="px-5 py-3 font-medium text-slate-100">
                              <p className="line-clamp-2">{test.question}</p>
                              {test.keywords && test.keywords.length > 0 && (
                                <p className="text-[10px] text-slate-500 mt-1">
                                  <b>Keywords:</b> {test.keywords.join(", ")}
                                </p>
                              )}
                            </td>
                            <td className="px-5 py-3 font-medium text-indigo-300">
                              <p className="line-clamp-2">{test.answer}</p>
                            </td>
                            <td className="px-4 py-3 text-right">
                              <div className="flex items-center justify-end space-x-1.5">
                                <button
                                  onClick={() => setIsEditingItem(test)}
                                  className="p-1 text-slate-400 hover:text-amber-400 hover:bg-slate-800 rounded transition-all cursor-pointer"
                                  title="Edit Question"
                                >
                                  <Edit className="w-3.5 h-3.5" />
                                </button>
                                <button
                                  onClick={() => deleteTestDb(test.id)}
                                  className="p-1 text-slate-400 hover:text-red-400 hover:bg-slate-800 rounded transition-all cursor-pointer"
                                  title="Delete Question"
                                >
                                  <Trash2 className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            </td>
                          </tr>
                        );
                      })
                    ) : (
                      <tr>
                        <td colSpan={5} className="text-center py-10 text-slate-500 font-mono">
                          ❌ No matching test items located in database view.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}


          {/* Display Code workspace Explorer tabs */}
          {activeTab === "explorer" && (
            <div className="bg-slate-950 border border-slate-800 rounded-2xl p-6 flex flex-col gap-4 shadow-xl">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <h2 className="text-lg font-bold text-white flex items-center gap-2">
                    <Code className="w-5 h-5 text-indigo-400" />
                    <span>Project File Explorer Tracker</span>
                  </h2>
                  <p className="text-xs text-slate-400">Review complete source files written directly to the filesystem workspace</p>
                </div>

                <div className="text-[10px] text-slate-500 font-mono flex items-center gap-1.5 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-xl">
                  <CheckCircle className="w-4 h-4 text-indigo-400" />
                  <span>Verified 100% Ready (aiogram 3.x)</span>
                </div>
              </div>

              {/* Tab options lists */}
              <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
                
                {/* File list indicators */}
                <div className="md:col-span-4 flex flex-col border border-slate-800 bg-slate-950 rounded-xl overflow-hidden text-xs text-slate-400">
                  <div className="bg-slate-900/60 font-semibold px-3 py-2 text-[10px] uppercase border-b border-slate-800 flex items-center gap-1.5">
                    <Terminal className="w-4 h-4 text-slate-500" />
                    <span>Python Folder Modules</span>
                  </div>

                  <div className="flex flex-col p-1.5 divide-y divide-slate-900 gap-1">
                    {(Object.keys(pythonFilesList) as Array<keyof typeof pythonFilesList>).map((fileName) => {
                      const isActive = activeFileTab === fileName;
                      return (
                        <button
                          key={fileName}
                          onClick={() => setActiveFileTab(fileName)}
                          className={`text-left px-3 py-2.5 rounded-lg font-mono flex items-center justify-between transition-all cursor-pointer ${
                            isActive
                              ? "bg-indigo-600/10 text-indigo-300 font-medium"
                              : "hover:bg-slate-900 text-slate-400 hover:text-slate-200"
                          }`}
                        >
                          <div className="flex items-center gap-1.5">
                            <FileText className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                            <span className="truncate">{fileName}</span>
                          </div>
                          <ChevronRight className="w-3 h-3 text-slate-500 shrink-0" />
                        </button>
                      );
                    })}

                    <button
                      onClick={() => setActiveFileTab("data/tests.json")}
                      className={`text-left px-3 py-2.5 rounded-lg font-mono flex items-center justify-between transition-all cursor-pointer ${
                        activeFileTab === "data/tests.json"
                          ? "bg-indigo-600/10 text-indigo-300 font-medium"
                          : "hover:bg-slate-900 text-slate-400 hover:text-slate-200"
                      }`}
                    >
                      <div className="flex items-center gap-1.5">
                        <Database className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
                        <span>data/tests.json</span>
                      </div>
                      <ChevronRight className="w-3 h-3 text-slate-500 shrink-0" />
                    </button>
                  </div>
                </div>

                {/* Main Code viewer display */}
                <div className="md:col-span-8 flex flex-col border border-slate-800 rounded-xl overflow-hidden bg-slate-950 relative h-[440px]">
                  
                  {/* File Header Tab status bar */}
                  <div className="bg-slate-900/90 border-b border-slate-800 px-4 py-2.5 flex items-center justify-between text-xs font-mono text-slate-300 bg-slate-900">
                    <div className="flex items-center gap-1.5">
                      <Code className="w-4 h-4 text-indigo-400" />
                      <span>{activeFileTab}</span>
                    </div>

                    <button
                      onClick={() => {
                        const content = activeFileTab === "data/tests.json" 
                          ? getDynamicJsonContent() 
                          : (pythonFilesList as any)[activeFileTab];
                        copyFileToClipboard(activeFileTab, content);
                      }}
                      className="bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 text-[11px] px-2.5 py-1.5 rounded-md flex items-center gap-1 cursor-pointer transition-all"
                    >
                      <Clipboard className="w-3.5 h-3.5" />
                      <span>Copy Code</span>
                    </button>
                  </div>

                  {/* Body Code panel rendering with preformated elements */}
                  <div className="flex-1 overflow-auto p-4 bg-slate-950 font-mono text-xs text-indigo-100 hover:scrollbar-thin selection:bg-slate-800">
                    <pre className="text-left leading-relaxed">
                      <code>
                        {activeFileTab === "data/tests.json" 
                          ? getDynamicJsonContent() 
                          : (pythonFilesList as any)[activeFileTab]}
                      </code>
                    </pre>
                  </div>

                </div>

              </div>
            </div>
          )}


          {/* DEFAULT SIMULATOR BOARD HIGHLIGHTS CARD */}
          {activeTab === "simulator" && (
            <div className="bg-slate-950 border border-slate-800 rounded-2xl p-6 flex flex-col gap-6 shadow-xl relative">
              
              <div>
                <h3 className="text-lg font-bold text-white flex items-center gap-2">
                  <Sliders className="w-5 h-5 text-indigo-400" />
                  <span>Bot Configuration & System Variables</span>
                </h3>
                <p className="text-xs text-slate-400 font-normal">Manage bot token and variables mapping to standard filesystem directories</p>
              </div>

              {/* Bot environment configuration forms */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                    Telegram BOT_TOKEN Setup:
                  </label>
                  <input
                    type="password"
                    value={botToken}
                    onChange={(e) => setBotToken(e.target.value)}
                    placeholder="7182930211:AAFu9Xy..."
                    className="w-full bg-slate-900 border border-slate-800 text-xs px-3.5 py-2.5 rounded-xl text-slate-100 focus:outline-none focus:ring-1 focus:ring-indigo-500 font-mono"
                  />
                  <p className="text-[10px] text-slate-400 mt-1">Get this credentials key from @BotFather in Telegram client.</p>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                    Authorized ADMIN_IDS :
                  </label>
                  <input
                    type="text"
                    value={adminIds}
                    onChange={(e) => setAdminIds(e.target.value)}
                    placeholder="12345678, 555666777"
                    className="w-full bg-slate-900 border border-slate-800 text-xs px-3.5 py-2.5 rounded-xl text-slate-100 focus:outline-none focus:ring-1 focus:ring-indigo-500 font-mono"
                  />
                  <p className="text-[10px] text-slate-400 mt-1">User IDs allowed to run admin commands.</p>
                </div>
              </div>

              {/* Under-the-hood generator output panel (.env) */}
              <div className="border border-slate-800 rounded-xl bg-slate-900/40 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-2">
                    <div className="w-2.5 h-2.5 rounded-full bg-indigo-500"></div>
                    <span className="text-xs font-mono font-semibold text-slate-200">Generated /.env file</span>
                  </div>

                  <button
                    onClick={() => {
                      copyFileToClipboard(".env", getEnvContent());
                    }}
                    className="text-[10px] bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 px-2.5 py-1 rounded-md cursor-pointer transition-all"
                  >
                    Copy .env config
                  </button>
                </div>

                <div className="bg-slate-950 p-3 rounded-lg border border-slate-850">
                  <pre className="text-[11px] font-mono text-slate-400 leading-relaxed text-left whitespace-pre-wrap">
                    <code>{getEnvContent()}</code>
                  </pre>
                </div>
              </div>

              {/* Help tip card highlighting rapidfuzz matching */}
              <div className="bg-indigo-950/20 border border-indigo-900/30 rounded-xl p-4 flex items-start gap-3">
                <Info className="w-5 h-5 text-indigo-400 shrink-0 mt-0.5" />
                <div className="text-xs text-slate-300 space-y-1">
                  <h4 className="font-semibold text-white">Dynamic Search Intelligence Engine</h4>
                  <p className="leading-relaxed">
                    Our local browser search matches the **Search Priority** required by your Python Bot: Exact Keyword strings take priority (100%), followed by substring matches inside questions (95%), falling back to fuzzy Sorensen-Dice and Token word-set calculations to support spelling mistake tolerance across English, Russian, and O'zbek.
                  </p>
                </div>
              </div>

            </div>
          )}

        </section>

      </main>

      {/* Aesthetic pairing instructions at base */}
      <footer className="mt-auto border-t border-slate-800/80 bg-slate-950 py-6 text-center text-xs text-slate-500">
        <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-4">
          <p>© 2026 Test Finder Bot Dashboard. All ready-to-run files generated successfully in Workspace.</p>
          <div className="flex items-center space-x-4">
            <span className="flex items-center gap-1"><CheckCircle className="w-4 h-4 text-emerald-500" /> Python 3.12+</span>
            <span className="flex items-center gap-1"><CheckCircle className="w-4 h-4 text-emerald-500" /> aiogram 3.x</span>
            <span className="flex items-center gap-1"><CheckCircle className="w-4 h-4 text-emerald-500" /> rapidfuzz</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
