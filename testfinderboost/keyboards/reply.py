from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder

def get_admin_keyboard() -> ReplyKeyboardMarkup:
    """
    Returns the persistent Admin panel keyboard.
    """
    builder = ReplyKeyboardBuilder()
    builder.button(text="📊 View Stats")
    builder.button(text="➕ Add New Test")
    builder.button(text="➕ Add Image Test")
    builder.button(text="📄 View Image Tests")
    builder.button(text="✏️ Edit Test")
    builder.button(text="❌ Delete Test")
    builder.button(text="⚙️ Toggle Answer Mode")
    builder.button(text="🚶 Exit Admin Panel")
    
    # Adjust matrix: 2 columns, then exit button on its own row
    builder.adjust(2, 2, 2, 1, 1)
    return builder.as_markup(resize_keyboard=True, placeholder="Select an admin action...")

def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """
    Returns a simple markup to cancel any active FSM state/flow.
    """
    builder = ReplyKeyboardBuilder()
    builder.button(text="❌ Cancel Operation")
    return builder.as_markup(resize_keyboard=True)
