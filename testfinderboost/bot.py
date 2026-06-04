import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

import config
from handlers.admin import admin_router
from handlers.user import user_router

# Configure detailed production-grade logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("test_finder_bot")

async def main():
    """
    Main entry point for starting the Test Finder Telegram Bot.
    Initializes the bot, dispatcher, mounts routers, and runs polling.
    """
    logger.info("Initializing Test Finder Bot...")

    # Guard check for API token
    if not config.BOT_TOKEN or config.BOT_TOKEN == "MY_GEMINI_API_KEY":
        logger.critical(
            "❌ BOT_TOKEN is missing or represents a default template value! "
            "Please configure the BOT_TOKEN variable inside your environment variables or config.py "
            "before running this bot."
        )
        sys.exit(1)

    # Initialize Bot client with HTML parsing by default
    bot = Bot(token=config.BOT_TOKEN)

    # Use RAM MemoryStorage for FSM state tracking during session loops
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # Mount routers
    # CRITICAL: admin_router must be registered BEFORE user_router so that admin commands and FSM text triggers Match
    # prior to the generic text search catch-all handler in user.py
    logger.info("Mounting Admin and User Routers...")
    dp.include_router(admin_router)
    dp.include_router(user_router)

    # Skip updates that occurred when bot was offline
    await bot.delete_webhook(drop_pending_updates=True)

    logger.info("Test Finder Bot started and polling for incoming updates! 🚀")
    try:
        await dp.start_polling(bot)
    except Exception as e:
        logger.critical(f"Bot execution halted due to unexpected error: {e}")
    finally:
        logger.info("Closing bot session...")
        await bot.session.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot execution manually stopped. Goodbye!")
