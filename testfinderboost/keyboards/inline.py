from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

def get_edit_fields_keyboard(test_id: int) -> InlineKeyboardMarkup:
    """
    Returns an inline keyboard to choose which field of a test to edit.
    """
    builder = InlineKeyboardBuilder()
    builder.button(text="📝 Edit Question", callback_data=f"edit_q_{test_id}")
    builder.button(text="🎯 Edit Answer", callback_data=f"edit_a_{test_id}")
    builder.button(text="🔑 Edit Keywords", callback_data=f"edit_k_{test_id}")
    builder.button(text="❌ Cancel", callback_data="cancel_edit")
    builder.adjust(1)
    return builder.as_markup()

def get_confirm_delete_keyboard(test_id: int) -> InlineKeyboardMarkup:
    """
    Returns an inline keyboard to confirm deleting a test.
    """
    builder = InlineKeyboardBuilder()
    builder.button(text="🇾🇪 Yes, Delete", callback_data=f"confirm_del_{test_id}")
    builder.button(text="❌ No, Cancel", callback_data="cancel_del")
    builder.adjust(2)
    return builder.as_markup()
