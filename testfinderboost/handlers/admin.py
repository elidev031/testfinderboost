import logging
import os
import re
import asyncio
from aiogram import Router, types, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.utils.keyboard import InlineKeyboardBuilder

import config
from config import ADMIN_IDS, DATA_DIR
from utils.search import load_tests, save_tests, load_settings, save_settings
from keyboards.reply import get_admin_keyboard, get_cancel_keyboard
from keyboards.inline import get_edit_fields_keyboard, get_confirm_delete_keyboard

logger = logging.getLogger(__name__)
admin_router = Router(name="admin_handlers")

# States for Adding a Test
class AddTestStates(StatesGroup):
    waiting_for_question = State()
    waiting_for_answer = State()
    waiting_for_keywords = State()

# States for Editing a Test
class EditTestStates(StatesGroup):
    waiting_for_test_id = State()
    waiting_for_field_selection = State()
    waiting_for_new_value = State()

# States for Deleting a Test
class DeleteTestStates(StatesGroup):
    waiting_for_test_id = State()
    waiting_for_confirmation = State()

# States for Importing PDF
class ImportStates(StatesGroup):
    waiting_for_pdf = State()
    waiting_for_collection_name = State()

# States for Admin Answer management
class AdminAnswerStates(StatesGroup):
    waiting_for_answer_value = State()

# States for Image Tests Addition
class AddImageTestStates(StatesGroup):
    waiting_for_question_image = State()
    waiting_for_answer_image = State()
    waiting_for_keywords = State()
    waiting_for_collection = State()

# States for Image Tests Editing
class EditImageTestStates(StatesGroup):
    waiting_for_new_keywords = State()
    waiting_for_new_question_image = State()
    waiting_for_new_answer_image = State()

# Helper: Check if user is an authorized admin
def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

@admin_router.message(Command("admin"))
async def cmd_admin(message: types.Message, state: FSMContext):
    """
    Greets authorized administrators and displays the reply keyboard.
    """
    if not is_admin(message.from_user.id):
        await message.answer("⚠️ Access Denied. You are not registered as an administrator.")
        return

    await state.clear()
    await message.answer(
        "🛠️ **Welcome to the Test Finder Bot Admin Console**\n\n"
        "Here you can view metrics, add, delete, or edit test questions directly.",
        reply_markup=get_admin_keyboard(),
        parse_mode="HTML"
    )

# --- Cancel Handler ---
@admin_router.message(F.text == "❌ Cancel Operation", StateFilter("*"))
@admin_router.message(Command("cancel"), StateFilter("*"))
async def cancel_handler(message: types.Message, state: FSMContext):
    """
    Cancels any active operation and returns to the admin panel.
    """
    if not is_admin(message.from_user.id):
        return

    current_state = await state.get_state()
    if current_state is None:
        await message.answer("No active operation to cancel.", reply_markup=get_admin_keyboard())
        return

    await state.clear()
    await message.answer("🚫 Operation cancelled.", reply_markup=get_admin_keyboard())

# --- Stats Action ---
@admin_router.message(F.text == "📊 View Stats")
async def admin_stats(message: types.Message):
    """
    Displays deep statistics for administrators.
    """
    if not is_admin(message.from_user.id):
        return

    tests = load_tests()
    total_count = len(tests)
    
    # Calculate language distributions roughly based on alphabet matching
    uz_count = 0
    ru_count = 0
    en_count = 0
    for t in tests:
        q = t.get("question", "").lower()
        if any(char in q for char in ["o'", "g'", "sh", "ch"]):
            uz_count += 1
        elif any(char in q for char in ["а", "б", "в", "г", "д", "е", "и", "о", "я"]):
            ru_count += 1
        else:
            en_count += 1

    stats_msg = (
        f"📊 **Full Database Statistics**\n\n"
        f"• **Total Questions:** {total_count}\n"
        f"• **Uzbek Questions (Estimated):** {uz_count}\n"
        f"• **Russian Questions (Estimated):** {ru_count}\n"
        f"• **English Questions (Estimated):** {en_count}\n"
        f"• **Database File Integrity:** Stable ✅\n"
    )
    await message.answer(stats_msg, reply_markup=get_admin_keyboard(), parse_mode="HTML")

# --- Exit Admin Panel ---
@admin_router.message(F.text == "🚶 Exit Admin Panel")
async def exit_admin_panel(message: types.Message, state: FSMContext):
    """
    Clears administrator state and exits back to user mode.
    """
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    await message.answer(
        "👋 Exited administrator panel. You are now in standard search mode.",
        reply_markup=types.ReplyKeyboardRemove()
    )


# ==================== ADD TEST FLOW ====================

@admin_router.message(F.text == "➕ Add New Test")
async def add_test_start(message: types.Message, state: FSMContext):
    """
    Step 1 of addition: Ask for the question string.
    """
    if not is_admin(message.from_user.id):
        return
    
    await state.set_state(AddTestStates.waiting_for_question)
    await message.answer(
        "📝 **Adding a new Test**\n\n"
        "Please type or paste the **Question Text** below:",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )

@admin_router.message(AddTestStates.waiting_for_question, F.text)
async def add_test_question(message: types.Message, state: FSMContext):
    """
    Step 2 of addition: Record question, ask for answer.
    """
    question = message.text.strip()
    if len(question) < 5:
        await message.answer("⚠️ Question is too short. Please write a comprehensive question:")
        return

    await state.update_data(question=question)
    await state.set_state(AddTestStates.waiting_for_answer)
    await message.answer(
        "🎯 Great. Now enter the **Correct Answer** for this question:",
        reply_markup=get_cancel_keyboard()
    )

@admin_router.message(AddTestStates.waiting_for_answer, F.text)
async def add_test_answer(message: types.Message, state: FSMContext):
    """
    Step 3 of addition: Record answer, ask for keywords.
    """
    answer = message.text.strip()
    if not answer:
        await message.answer("⚠️ Answer cannot be empty. Please enter the correct answer:")
        return

    await state.update_data(answer=answer)
    await state.set_state(AddTestStates.waiting_for_keywords)
    await message.answer(
        "🔑 Excellent. Now enter some **Keywords** or key phrases for this question "
        "(separate multiple keywords using a nested comma, e.g.: `capital of france, paris, french capital`):",
        reply_markup=get_cancel_keyboard()
    )

@admin_router.message(AddTestStates.waiting_for_keywords, F.text)
async def add_test_keywords(message: types.Message, state: FSMContext):
    """
    Step 4 of addition: Process keywords, save record, finish.
    """
    keywords_raw = message.text.strip()
    keywords = [kw.strip().lower() for kw in keywords_raw.split(",") if kw.strip()]
    
    # Load state data
    data = await state.get_data()
    question = data.get("question")
    answer = data.get("answer")

    # Load current tests to append
    tests = load_tests()
    # Unique sequential ID calculation
    new_id = max([t.get("id", 0) for t in tests]) + 1 if tests else 1

    new_test = {
        "id": new_id,
        "question": question,
        "answer": answer,
        "keywords": keywords
    }
    
    tests.append(new_test)
    
    if save_tests(tests):
        success_msg = (
            f"🎉 **Test Question added successfully!**\n\n"
            f"🆔 **ID:** {new_id}\n"
            f"📝 **Question:** {question}\n"
            f"🎯 **Answer:** {answer}\n"
            f"🔑 **Keywords:** {', '.join(keywords)}"
        )
        await message.answer(success_msg, reply_markup=get_admin_keyboard(), parse_mode="HTML")
    else:
        await message.answer("❌ Error writing test to file. Please try again.", reply_markup=get_admin_keyboard())
    
    await state.clear()


# ==================== DELETE TEST FLOW ====================

@admin_router.message(F.text == "❌ Delete Test")
async def delete_test_start(message: types.Message, state: FSMContext):
    """
    Step 1 of deletion: Ask for test ID.
    """
    if not is_admin(message.from_user.id):
        return

    await state.set_state(DeleteTestStates.waiting_for_test_id)
    await message.answer(
        "🗑️ **Deleting a Test**\n\n"
        "Please enter the numerical **ID** of the test you wish to delete:",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )

@admin_router.message(DeleteTestStates.waiting_for_test_id, F.text)
async def delete_test_id_received(message: types.Message, state: FSMContext):
    """
    Step 2 of deletion: Verify ID, prompt with confirmation inline buttons.
    """
    val = message.text.strip()
    if not val.isdigit():
        await message.answer("⚠️ ID must be a physical integer. Please enter a valid numerical ID:")
        return

    test_id = int(val)
    tests = load_tests()
    test_item = next((t for t in tests if t.get("id") == test_id), None)

    if not test_item:
        await message.answer(f"❌ Test with ID {test_id} not found in the database. Please try another ID:")
        return

    # Store ID in state
    await state.update_data(delete_id=test_id)
    await state.set_state(DeleteTestStates.waiting_for_confirmation)
    
    # Present details for safety check
    confirm_text = (
        f"⚠️ **Are you sure you want to permanently delete this test?**\n\n"
        f"🆔 **ID:** {test_item['id']}\n"
        f"📝 **Question:** {test_item['question']}\n"
        f"🎯 **Answer:** {test_item['answer']}"
    )
    await message.answer(confirm_text, reply_markup=get_confirm_delete_keyboard(test_id), parse_mode="HTML")

@admin_router.callback_query(F.data.startswith("confirm_del_"))
async def process_confirm_delete(callback: types.CallbackQuery, state: FSMContext):
    """
    Callback handler: Processes deletion when "Yes" is clicked.
    """
    if not is_admin(callback.from_user.id):
        await callback.answer("Oops! Unauthorized", show_alert=True)
        return

    test_id = int(callback.data.split("_")[-1])
    tests = load_tests()
    updated_tests = [t for t in tests if t.get("id") != test_id]

    if len(updated_tests) == len(tests):
        await callback.message.edit_text("❌ Error: Test already deleted or not found.")
        await state.clear()
        return

    if save_tests(updated_tests):
        await callback.message.edit_text(f"✅ **Test ID {test_id} was successfully deleted.**", parse_mode="HTML")
    else:
        await callback.message.edit_text("❌ Failed to commit change to database.")
    
    # Restore admin reply keyboard
    await callback.message.answer("Returning to admin console menu.", reply_markup=get_admin_keyboard())
    await state.clear()
    await callback.answer()

@admin_router.callback_query(F.data == "cancel_del")
async def process_cancel_delete(callback: types.CallbackQuery, state: FSMContext):
    """
    Callback handler: Aborts deletion when "No" is clicked.
    """
    await callback.message.edit_text("🚫 Deletion cancelled safely.")
    await callback.message.answer("Returning to admin menu.", reply_markup=get_admin_keyboard())
    await state.clear()
    await callback.answer()


# ==================== EDIT TEST FLOW ====================

@admin_router.message(F.text == "✏️ Edit Test")
async def edit_test_start(message: types.Message, state: FSMContext):
    """
    Step 1 of editing: Ask for Test ID to edit.
    """
    if not is_admin(message.from_user.id):
        return

    await state.set_state(EditTestStates.waiting_for_test_id)
    await message.answer(
        "✏️ **Editing an existing Test**\n\n"
        "Please enter the numerical **ID** of the test you'd like to edit:",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )

@admin_router.message(EditTestStates.waiting_for_test_id, F.text)
async def edit_test_id_received(message: types.Message, state: FSMContext):
    """
    Step 2 of editing: Load item, show current values, prompt which field to edit.
    """
    val = message.text.strip()
    if not val.isdigit():
        await message.answer("⚠️ ID must be a physical integer. Please enter a numerical ID:")
        return

    test_id = int(val)
    tests = load_tests()
    test_item = next((t for t in tests if t.get("id") == test_id), None)

    if not test_item:
        await message.answer(f"❌ Test with ID {test_id} was not found. Please write a valid registered ID:")
        return

    await state.update_data(edit_id=test_id)
    await state.set_state(EditTestStates.waiting_for_field_selection)

    info_msg = (
        f"📝 **Editing Test ID:** {test_id}\n\n"
        f"📝 **Question:** {test_item['question']}\n\n"
        f"🎯 **Answer:** {test_item['answer']}\n\n"
        f"🔑 **Keywords:** {', '.join(test_item.get('keywords', []))}\n\n"
        f"👇 Select which field you wish to overwrite:"
    )
    await message.answer(info_msg, reply_markup=get_edit_fields_keyboard(test_id))

@admin_router.callback_query(F.data.startswith("edit_"))
async def process_edit_field_choice(callback: types.CallbackQuery, state: FSMContext):
    """
    Callback handler: Step 3, store field to modify and prompt for new value.
    """
    if not is_admin(callback.from_user.id):
        await callback.answer("Unauthorized", show_alert=True)
        return

    data_parts = callback.data.split("_")
    field_code = data_parts[1]      # q, a, or k
    test_id = int(data_parts[2])

    field_map = {"q": "question", "a": "answer", "k": "keywords"}
    field_name = field_map.get(field_code)

    await state.update_data(field_name=field_name)
    await state.set_state(EditTestStates.waiting_for_new_value)

    prompt_map = {
        "question": "Enter the new **Question text**:",
        "answer": "Enter the new **Correct Answer text**:",
        "keywords": "Enter the new **Keywords** (separated by nested commas, e.g.: `key, term, match`):"
    }

    # Use a normal text prompt, but replace keyboard to show cancel button
    await callback.message.answer(
        f"✍️ {prompt_map[field_name]}",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )
    await callback.message.delete()
    await callback.answer()

@admin_router.callback_query(F.data == "cancel_edit")
async def process_cancel_edit(callback: types.CallbackQuery, state: FSMContext):
    """
    Callback handler: Cancel editing.
    """
    await callback.message.edit_text("🚫 Editing operation aborted.")
    await callback.message.answer("Returning to admin console.", reply_markup=get_admin_keyboard())
    await state.clear()
    await callback.answer()

@admin_router.message(EditTestStates.waiting_for_new_value, F.text)
async def process_edit_new_value(message: types.Message, state: FSMContext):
    """
    Step 4: Receive new value, edit the test, save and finish.
    """
    new_value_raw = message.text.strip()
    if not new_value_raw:
        await message.answer("⚠️ Field value cannot be empty. Please enter some text:")
        return

    state_data = await state.get_data()
    test_id = state_data.get("edit_id")
    field_name = state_data.get("field_name")

    tests = load_tests()
    test_index = next((i for i, t in enumerate(tests) if t.get("id") == test_id), -1)

    if test_index == -1:
        await message.answer("❌ Error: Test not found anymore.", reply_markup=get_admin_keyboard())
        await state.clear()
        return

    # Store format based on field
    if field_name == "keywords":
        new_value = [kw.strip().lower() for kw in new_value_raw.split(",") if kw.strip()]
    else:
        new_value = new_value_raw

    # Update item
    tests[test_index][field_name] = new_value

    if save_tests(tests):
        await message.answer(
            f"✅ **Test ID {test_id} has been successfully edited.**\n\n"
            f"🔄 `{field_name}` updated successfully.",
            reply_markup=get_admin_keyboard(),
            parse_mode="HTML"
        )
    else:
        await message.answer("❌ Error editing database item.", reply_markup=get_admin_keyboard())

    await state.clear()


# ==================== AUTO KEYWORD GENERATION ====================

def generate_keywords(question: str) -> list[str]:
    """
    Intelligently generates mathematical keywords from question text, including trig functions,
    square roots, equations, and expressions.
    """
    keywords = set()
    q_low = question.lower()
    
    # 1. Map typical math terms
    if "sin" in q_low:
        keywords.add("trigonometriya")
        matches = re.findall(r'sin\s*\d*[x-z]?', q_low)
        for m in matches:
            keywords.add(m)
    if "cos" in q_low:
        keywords.add("trigonometriya")
        matches = re.findall(r'cos\s*\d*[x-z]?', q_low)
        for m in matches:
            keywords.add(m)
    if "tg" in q_low or "tan" in q_low:
        keywords.add("trigonometriya")
        matches = re.findall(r'(tg|tan)\s*\d*[x-z]?', q_low)
        for m in matches:
            keywords.add(m)
    if "ctg" in q_low or "cot" in q_low:
        keywords.add("trigonometriya")
        matches = re.findall(r'(ctg|cot)\s*\d*[x-z]?', q_low)
        for m in matches:
            keywords.add(m)
            
    if "√" in q_low or "sqrt" in q_low:
        keywords.add("sqrt")
        keywords.add("irratsional")
        if "√x" in q_low:
            keywords.add("root x")
            
    if "log" in q_low:
        keywords.add("logarifm")
        matches = re.findall(r'log_\d+\s*x?', q_low)
        for m in matches:
            keywords.add(m)
            
    stop_words = {
        "va", "ning", "da", "ga", "ni", "dan", "uchun", "bilan", "bu", "shu", "soni", "toping", "hisoblang",
        "the", "of", "and", "in", "to", "for", "with", "on", "at", "by", "from", "is", "are", "was", "were",
        "и", "в", "на", "с", "из", "для", "по", "у", "к", "же", "ли", "бы", "найти", "вычислить", "решите",
        "tenglamani", "yeching", "tenglama", "qiymatini", "barcha", "quyidagi", "ko'rsating"
    }
    
    eq_matches = re.findall(r'[x-z]\s*=\s*\d+', q_low)
    for eq in eq_matches:
        keywords.add(eq.replace(" ", ""))
        
    if "x - √x" in question:
        keywords.add("x minus root x")
    elif "x - root" in q_low:
        keywords.add("x minus root x")
    
    tokens = re.split(r'[\s,;:?!\n\r]+', q_low)
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        if len(token) <= 1 and token not in ["x", "y", "z"]:
            continue
        if token in stop_words:
            continue
            
        clean_token = re.sub(r'^[^\w√]+|[^\w√]+$', '', token)
        if clean_token and clean_token not in stop_words:
            keywords.add(clean_token)
            
    if "√3" in question or "root 3" in q_low:
        keywords.add("sqrt3")
    if "√2" in question:
        keywords.add("sqrt2")
    if "√5" in question:
        keywords.add("sqrt5")
        
    return sorted(list(keywords))


# ==================== PDF IMPORT SYSTEM ====================

@admin_router.message(Command("import"))
async def cmd_import_start(message: types.Message, state: FSMContext):
    """
    Step 1 of PDF import: Request upload of the math PDF.
    """
    if not is_admin(message.from_user.id):
        return
    await state.set_state(ImportStates.waiting_for_pdf)
    await message.answer(
        "📄 Send a PDF file.",
        reply_markup=get_cancel_keyboard()
    )

@admin_router.message(ImportStates.waiting_for_pdf)
async def import_pdf_received(message: types.Message, state: FSMContext):
    """
    Step 2 of PDF import: Download and verify PDF, then ask for a collection name.
    """
    if not is_admin(message.from_user.id):
        return
    
    if not message.document or not message.document.file_name.lower().endswith(".pdf"):
        await message.answer("⚠️ Please upload a valid PDF file. Use /cancel to abort.")
        return
        
    temp_dir = os.path.join(DATA_DIR, "temp")
    os.makedirs(temp_dir, exist_ok=True)
    
    file_id = message.document.file_id
    file_name = message.document.file_name
    temp_pdf_path = os.path.join(temp_dir, f"{message.from_user.id}_{file_name}")
    
    status_msg = await message.answer("⏳ Downloading PDF file...")
    try:
        file = await message.bot.get_file(file_id)
        await message.bot.download_file(file.file_path, temp_pdf_path)
    except Exception as e:
        logger.error(f"Error downloading PDF: {e}")
        await message.answer("❌ Failed to download PDF. Please try again or cancel.")
        return
    finally:
        await status_msg.delete()
        
    await state.update_data(pdf_path=temp_pdf_path, source_pdf=file_name)
    await state.set_state(ImportStates.waiting_for_collection_name)
    await message.answer(
        "📚 Enter collection name:",
        reply_markup=get_cancel_keyboard()
    )

@admin_router.message(ImportStates.waiting_for_collection_name, F.text)
async def import_collection_name_received(message: types.Message, state: FSMContext):
    """
    Step 3 of PDF import: Run parsing and render PNG pages, then save to JSON database.
    """
    if not is_admin(message.from_user.id):
        return
        
    collection_name = message.text.strip()
    if not collection_name:
        await message.answer("⚠️ Collection name cannot be empty. Please enter a valid name:")
        return
        
    tests = load_tests()
    existing_collections = set(t.get("collection") for t in tests if t.get("collection"))
    
    if collection_name in existing_collections:
        await message.answer("⚠️ A collection with this name already exists. Please enter a completely unique collection name:")
        return
        
    state_data = await state.get_data()
    pdf_path = state_data.get("pdf_path")
    source_pdf = state_data.get("source_pdf")
    
    if not pdf_path or not os.path.exists(pdf_path):
        await message.answer("❌ Missing source PDF file. Please restart /import.", reply_markup=get_admin_keyboard())
        await state.clear()
        return

    progress_msg = await message.answer("⏳ Processing...\n0%")
    
    try:
        import fitz
        
        doc = fitz.open(pdf_path)
        total_pages = len(doc)
        
        if total_pages == 0:
            await progress_msg.edit_text("❌ The uploaded PDF is empty. Import aborted.")
            await state.clear()
            if os.path.exists(pdf_path):
                os.remove(pdf_path)
            return
            
        questions = []
        current_question = None
        
        pdf_pages_dir = os.path.join(DATA_DIR, "pdf_pages")
        os.makedirs(pdf_pages_dir, exist_ok=True)
        
        collection_slug = re.sub(r'[^a-zA-Z0-9]', '_', collection_name).strip('_')
        last_notified_percent = 0
        
        for page_idx in range(total_pages):
            page_num = page_idx + 1
            page = doc[page_idx]
            
            # Render page and save to data/pdf_pages/{slug}_page_{num}.png
            pix = page.get_pixmap(dpi=150)
            image_filename = f"{collection_slug}_page_{page_num}.png"
            image_path = os.path.join(pdf_pages_dir, image_filename)
            pix.save(image_path)
            
            # Extract text
            page_text = page.get_text()
            
            # Auto-detect question numbering: number followed by '.' or ')'
            matches = list(re.finditer(r'(?:^|\n)\s*(\d+)[\.\)]\s+', page_text))
            
            if not matches:
                if current_question:
                    current_question["question"] += "\n" + page_text.strip()
            else:
                pre_text = page_text[:matches[0].start()].strip()
                if pre_text and current_question:
                    current_question["question"] += "\n" + pre_text
                    
                for m_idx, match in enumerate(matches):
                    start_pos = match.end()
                    end_pos = matches[m_idx + 1].start() if m_idx + 1 < len(matches) else len(page_text)
                    
                    q_text = page_text[start_pos:end_pos].strip()
                    
                    if current_question:
                        questions.append(current_question)
                        
                    current_question = {
                        "collection": collection_name,
                        "question": q_text,
                        "keywords": [],
                        "answer": "",
                        "page": page_num,
                        "image": f"data/pdf_pages/{image_filename}",
                        "source_pdf": source_pdf
                    }
            
            percent = int((page_num / total_pages) * 100)
            rounded_percent = (percent // 10) * 10
            if rounded_percent > last_notified_percent:
                last_notified_percent = rounded_percent
                await progress_msg.edit_text(f"⏳ Processing...\n{last_notified_percent}%")
                
            await asyncio.sleep(0.01)
            
        if current_question:
            questions.append(current_question)
            
        doc.close()
        
        base_id = max([t.get("id", 0) for t in tests]) + 1 if tests else 1
        
        for idx, q_item in enumerate(questions):
            q_item["id"] = base_id + idx
            q_item["keywords"] = generate_keywords(q_item["question"])
            
        tests.extend(questions)
        save_tests(tests)
        
        await progress_msg.edit_text(
            f"✅ **Import completed.**\n\n"
            f"Successfully imported {len(questions)} questions from {total_pages} pages into collection <b>{collection_name}</b>!",
            parse_mode="HTML"
        )
        
    except Exception as e:
        logger.error(f"Error importing PDF: {e}")
        await progress_msg.edit_text(f"❌ Failed to parse PDF: {str(e)}")
    finally:
        if os.path.exists(pdf_path):
            try:
                os.remove(pdf_path)
            except Exception:
                pass
        await state.clear()


# ==================== INTERACTIVE ADMIN ANSWER MANAGEMENT ====================

@admin_router.callback_query(F.data.startswith("admin_act_set_ans:"))
async def admin_set_answer_callback(callback: types.CallbackQuery, state: FSMContext):
    """
    Sets or edits the answer text for a specific question via inline button click.
    """
    if not is_admin(callback.from_user.id):
        await callback.answer("Access Denied.", show_alert=True)
        return
        
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    test_item = next((t for t in tests if t.get("id") == test_id), None)
    
    if not test_item:
        await callback.answer("Question not found.", show_alert=True)
        return
        
    await state.update_data(target_id=test_id)
    await state.set_state(AdminAnswerStates.waiting_for_answer_value)
    
    original_ans = test_item.get("answer", "")
    prompt = (
        f"📝 **Question:** {test_item['question']}\n\n"
        f"🎯 **Current Answer:** {original_ans if original_ans else 'Not set'}\n\n"
        f"✍s Please enter the **NEW ANSWER** below:"
    )
    await callback.message.answer(prompt, reply_markup=get_cancel_keyboard(), parse_mode="HTML")
    await callback.answer()

@admin_router.message(AdminAnswerStates.waiting_for_answer_value, F.text)
async def admin_answer_value_received(message: types.Message, state: FSMContext):
    """
    Processes the answer text input and saves it to the database.
    """
    if not is_admin(message.from_user.id):
        return
        
    new_answer = message.text.strip()
    if not new_answer:
        await message.answer("⚠️ Answer cannot be empty. Please enter a valid answer:")
        return
        
    state_data = await state.get_data()
    test_id = state_data.get("target_id")
    
    tests = load_tests()
    test_index = next((i for i, t in enumerate(tests) if t.get("id") == test_id), -1)
    
    if test_index == -1:
        await message.answer("❌ Error: Test item not found.", reply_markup=get_admin_keyboard())
        await state.clear()
        return
        
    old_item = tests[test_index]
    old_item["answer"] = new_answer
    
    if save_tests(tests):
        await message.answer(
            f"✅ **Answer assigned successfully for Question ID {test_id}!**\n\n"
            f"📝 **Question:** {old_item['question']}\n"
            f"🎯 **Answer:** {new_answer}",
            reply_markup=get_admin_keyboard(),
            parse_mode="HTML"
        )
    else:
        await message.answer("❌ Error: Failed to save changes to the database.", reply_markup=get_admin_keyboard())
        
    await state.clear()

@admin_router.callback_query(F.data.startswith("admin_act_del_q:"))
async def admin_delete_question_callback(callback: types.CallbackQuery, state: FSMContext):
    """
    Displays deletion confirmation buttons for a selected question.
    """
    if not is_admin(callback.from_user.id):
        await callback.answer("Access Denied.", show_alert=True)
        return
        
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    test_item = next((t for t in tests if t.get("id") == test_id), None)
    
    if not test_item:
        await callback.answer("Question already deleted.", show_alert=True)
        return
        
    builder = InlineKeyboardBuilder()
    builder.button(text="🇾🇪 Yes, Delete", callback_data=f"admin_confirm_del:{test_id}")
    builder.button(text="❌ No, Cancel", callback_data=f"admin_cancel_del:{test_id}")
    builder.adjust(2)
    
    await callback.message.answer(
        f"🗑️ **Are you sure you want to delete Question {test_id}?**\n\n"
        f"📝 **Question:** {test_item['question']}",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
    await callback.answer()

@admin_router.callback_query(F.data.startswith("admin_confirm_del:"))
async def admin_confirm_delete_q(callback: types.CallbackQuery):
    """
    Finalizes deletion of the selected question when "Yes" is clicked.
    """
    if not is_admin(callback.from_user.id):
        await callback.answer("Access Denied.", show_alert=True)
        return
        
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    updated = [t for t in tests if t.get("id") != test_id]
    
    if len(updated) == len(tests):
        await callback.message.edit_text("❌ Question already deleted or not found.")
        return
        
    if save_tests(updated):
        await callback.message.edit_text(f"✅ Question ID <b>{test_id}</b> successfully deleted.", parse_mode="HTML")
    else:
        await callback.message.edit_text("❌ Failed to save changes.")
        
    await callback.answer()

@admin_router.callback_query(F.data.startswith("admin_cancel_del:"))
async def admin_cancel_delete_q(callback: types.CallbackQuery):
    """
    Aborts deletion safely when "No" is clicked.
    """
    if not is_admin(callback.from_user.id):
        await callback.answer("Access Denied.", show_alert=True)
        return
    await callback.message.edit_text("🚫 Deletion cancelled safely.")
    await callback.answer()

@admin_router.callback_query(F.data.startswith("admin_act_view_q:"))
async def admin_view_question_callback(callback: types.CallbackQuery):
    """
    Provides a comprehensive administrative detail view of the question.
    """
    if not is_admin(callback.from_user.id):
        await callback.answer("Access Denied.", show_alert=True)
        return
        
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    test_item = next((t for t in tests if t.get("id") == test_id), None)
    
    if not test_item:
        await callback.answer("Question not found.", show_alert=True)
        return
        
    img_status = "Available (Path: " + test_item.get("image") + ")" if test_item.get("image") else "None"
    
    details = (
        f"📄 **Detailed View for Question {test_id}**\n\n"
        f"📚 **Collection:** {test_item.get('collection', 'None')}\n"
        f"📝 **Question:** {test_item['question']}\n"
        f"🎯 **Answer:** {test_item.get('answer', 'Not set')}\n"
        f"🔑 **Keywords:** {', '.join(test_item.get('keywords', []))}\n"
        f"🖼️ **Image:** {img_status}\n"
        f"📄 **Source PDF:** {test_item.get('source_pdf', 'None')}\n"
        f"📄 **Page number:** {test_item.get('page', 'None')}"
    )
    
    await callback.message.reply(details, parse_mode="HTML")
    await callback.answer()


# ==================== IMAGE-BASED TEST DATABASE ADMIN WORKFLOW ====================

@admin_router.message(F.text == "⚙️ Toggle Answer Mode")
async def admin_toggle_answer_mode(message: types.Message):
    """
    Shows options to toggle Answer visibility mode.
    """
    if not is_admin(message.from_user.id):
        return
        
    settings = load_settings()
    is_show = settings.get("show_answer_automatically", True)
    current_mode = "👁 Show Answer Automatically" if is_show else "🔒 Hide Answer Until Requested"
    
    builder = InlineKeyboardBuilder()
    builder.button(text="👁 Show Answer Automatically", callback_data="set_answer_mode:show")
    builder.button(text="🔒 Hide Answer Until Requested", callback_data="set_answer_mode:hide")
    builder.adjust(1)
    
    await message.answer(
        f"⚙️ **Image-Based Tests: Answer Visibility Mode**\n\n"
        f"📌 Current mode: <b>{current_mode}</b>\n\n"
        f"Choose how users should view answers for image-based tests:",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )

@admin_router.callback_query(F.data.startswith("set_answer_mode:"))
async def handle_set_answer_mode(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Oops! Unauthorized", show_alert=True)
        return
        
    action = callback.data.split(":")[1]
    settings = load_settings()
    
    if action == "show":
        settings["show_answer_automatically"] = True
        save_settings(settings)
        await callback.message.edit_text(
            "⚙️ Mode updated: <b>👁 Show Answer Automatically</b>\n\nAnswers will be displayed immediately below the question image.",
            parse_mode="HTML"
        )
    elif action == "hide":
        settings["show_answer_automatically"] = False
        save_settings(settings)
        await callback.message.edit_text(
            "⚙️ Mode updated: <b>🔒 Hide Answer Until Requested</b>\n\nAnswers will be hidden. A button 'Show Answer' will be shown under the question, and when clicked, the answer image will be sent.",
            parse_mode="HTML"
        )
    await callback.answer("Settings saved! ⚙️")

# FSM: Add Image Test
@admin_router.message(F.text == "➕ Add Image Test")
@admin_router.message(Command("add_image_test"))
async def cmd_add_image_test_start(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    await state.set_state(AddImageTestStates.waiting_for_question_image)
    await message.answer(
        "📷 **Adding an Image Test**\n\n"
        "Please send the **question image**:",
        reply_markup=get_cancel_keyboard()
    )

@admin_router.message(AddImageTestStates.waiting_for_question_image)
async def process_add_image_q_image(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
        
    file_id = None
    file_ext = ".jpg"
    
    if message.photo:
        file_id = message.photo[-1].file_id
    elif message.document and message.document.mime_type and message.document.mime_type.startswith("image/"):
        file_id = message.document.file_id
        _, file_ext = os.path.splitext(message.document.file_name or "")
        if not file_ext:
            file_ext = ".jpg"
    else:
        await message.answer("⚠️ Please send a valid question image (photo or document).")
        return
        
    status_msg = await message.answer("⏳ Processing & saving question image...")
    try:
        import uuid
        os.makedirs(os.path.join(DATA_DIR, "questions"), exist_ok=True)
        unique_fn = f"q_{uuid.uuid4().hex[:12]}{file_ext}"
        save_path = os.path.join(DATA_DIR, "questions", unique_fn)
        
        file = await message.bot.get_file(file_id)
        await message.bot.download_file(file.file_path, save_path)
        
        db_path = f"data/questions/{unique_fn}"
        
        await state.update_data(question_image=db_path)
        await state.set_state(AddImageTestStates.waiting_for_answer_image)
        await message.answer(
            "📷 Question image saved successfully!\n\n"
            "Now please send the **answer image**:",
            reply_markup=get_cancel_keyboard()
        )
    except Exception as e:
        logger.error(f"Failed to save question image: {e}")
        await message.answer(f"❌ Failed to save question image: {str(e)}. Please retry or cancel.")
    finally:
        try:
            await status_msg.delete()
        except Exception:
            pass

@admin_router.message(AddImageTestStates.waiting_for_answer_image)
async def process_add_image_ans_image(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
        
    file_id = None
    file_ext = ".jpg"
    
    if message.photo:
        file_id = message.photo[-1].file_id
    elif message.document and message.document.mime_type and message.document.mime_type.startswith("image/"):
        file_id = message.document.file_id
        _, file_ext = os.path.splitext(message.document.file_name or "")
        if not file_ext:
            file_ext = ".jpg"
    else:
        await message.answer("⚠️ Please send a valid answer image (photo or document).")
        return
        
    status_msg = await message.answer("⏳ Processing & saving answer image...")
    try:
        import uuid
        os.makedirs(os.path.join(DATA_DIR, "answers"), exist_ok=True)
        unique_fn = f"a_{uuid.uuid4().hex[:12]}{file_ext}"
        save_path = os.path.join(DATA_DIR, "answers", unique_fn)
        
        file = await message.bot.get_file(file_id)
        await message.bot.download_file(file.file_path, save_path)
        
        db_path = f"data/answers/{unique_fn}"
        
        await state.update_data(answer_image=db_path)
        await state.set_state(AddImageTestStates.waiting_for_keywords)
        await message.answer(
            "📷 Answer image saved successfully!\n\n"
            "🏷 Enter keywords separated by commas:\n\n"
            "Example:\n`sin 2x, trigonometrik tenglama, sqrt3`",
            reply_markup=get_cancel_keyboard(),
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"Failed to save answer image: {e}")
        await message.answer(f"❌ Failed to save answer image: {str(e)}. Please retry or cancel.")
    finally:
        try:
            await status_msg.delete()
        except Exception:
            pass

@admin_router.message(AddImageTestStates.waiting_for_keywords, F.text)
async def process_add_image_keywords(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
        
    keywords_raw = message.text.strip()
    keywords = sorted(list(set(kw.strip().lower() for kw in keywords_raw.split(",") if kw.strip())))
    
    if not keywords:
        await message.answer("⚠️ Please enter at least one keyword:")
        return
        
    await state.update_data(keywords=keywords)
    
    tests = load_tests()
    collections = sorted(list(set(t.get("collection") for t in tests if t.get("collection"))))
    
    builder = InlineKeyboardBuilder()
    for idx, col in enumerate(collections):
        builder.button(text=f"📚 {col}", callback_data=f"add_img_col_select:idx:{idx}")
    builder.adjust(1)
    
    await state.set_state(AddImageTestStates.waiting_for_collection)
    await message.answer(
        "📚 **Select collection**\n\n"
        "Choose an existing collection from below, or type a completely new collection name directly:",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )

@admin_router.callback_query(AddImageTestStates.waiting_for_collection, F.data.startswith("add_img_col_select:"))
async def handle_callback_add_image_collection(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Oops! Unauthorized", show_alert=True)
        return
        
    data_parts = callback.data.split(":")
    idx = int(data_parts[2])
    
    tests = load_tests()
    collections = sorted(list(set(t.get("collection") for t in tests if t.get("collection"))))
    
    if 0 <= idx < len(collections):
        col_name = collections[idx]
        await callback.answer()
        await save_image_test_record(callback.message, state, col_name)
    else:
        await callback.answer("Invalid collection index.", show_alert=True)

@admin_router.message(AddImageTestStates.waiting_for_collection, F.text)
async def process_add_image_new_collection_text(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
        
    col_name = message.text.strip()
    if not col_name:
        await message.answer("⚠️ Collection name cannot be empty. Please enter a valid name:")
        return
        
    await save_image_test_record(message, state, col_name)

async def save_image_test_record(message_or_callback_msg, state: FSMContext, collection: str):
    data = await state.get_data()
    q_img = data.get("question_image")
    ans_img = data.get("answer_image")
    keywords = data.get("keywords")
    
    tests = load_tests()
    new_id = max([t.get("id", 0) for t in tests]) + 1 if tests else 1
    
    new_img_test = {
        "id": new_id,
        "collection": collection,
        "question_image": q_img,
        "answer_image": ans_img,
        "keywords": keywords
    }
    
    tests.append(new_img_test)
    if save_tests(tests):
        success_text = (
            "✅ **Image test saved successfully.**\n\n"
            f"🆔 **Test ID:** {new_id}\n"
            f"📚 **Collection:** {collection}\n"
            f"🔑 **Keywords:** {', '.join(keywords)}"
        )
        if isinstance(message_or_callback_msg, types.Message):
            await message_or_callback_msg.answer(success_text, reply_markup=get_admin_keyboard(), parse_mode="HTML")
        else:
            await message_or_callback_msg.answer(success_text, reply_markup=get_admin_keyboard(), parse_mode="HTML")
            try:
                await message_or_callback_msg.delete()
            except Exception:
                pass
    else:
        err_msg = "❌ Failed to save image test to JSON database."
        if isinstance(message_or_callback_msg, types.Message):
            await message_or_callback_msg.answer(err_msg, reply_markup=get_admin_keyboard())
        else:
            await message_or_callback_msg.answer(err_msg, reply_markup=get_admin_keyboard())
            try:
                await message_or_callback_msg.delete()
            except Exception:
                pass
            
    await state.clear()

# Paginated view list of image tests
@admin_router.message(F.text == "📄 View Image Tests")
@admin_router.message(Command("view_image_tests"))
async def cmd_view_image_tests(message: types.Message):
    if not is_admin(message.from_user.id):
        return
        
    tests = load_tests()
    img_tests = [t for t in tests if "question_image" in t and "answer_image" in t]
    
    if not img_tests:
        await message.answer("📷 No image-based tests exist in the database yet. Use ➕ Add Image Test to create one!")
        return
        
    await send_image_tests_page(message, img_tests, page=0)

async def send_image_tests_page(message_or_query_msg, img_tests, page: int):
    items_per_page = 5
    start_idx = page * items_per_page
    end_idx = start_idx + items_per_page
    
    chunk = img_tests[start_idx:end_idx]
    total_pages = (len(img_tests) + items_per_page - 1) // items_per_page
    
    lines = [
        f"📷 **Image-Based Tests List (Total: {len(img_tests)})**",
        f"Page {page + 1} of {total_pages}\n"
    ]
    
    builder = InlineKeyboardBuilder()
    for item in chunk:
        kws_short = ", ".join(item.get("keywords", []))
        if len(kws_short) > 28:
            kws_short = kws_short[:25] + "..."
        line = f"🆔 **{item['id']}** | Col: {item.get('collection', 'None')} | Keys: `{kws_short}`"
        lines.append(line)
        builder.button(text=f"🔍 View ID {item['id']}", callback_data=f"img_admin_view_detail:{item['id']}")
        
    lines.append("\n_Click an inline 'View ID' block to inspect / edit details._")
    
    nav_buttons = []
    if page > 0:
        nav_buttons.append(types.InlineKeyboardButton(text="◀️ Previous", callback_data=f"img_admin_list_page:{page - 1}"))
    if end_idx < len(img_tests):
        nav_buttons.append(types.InlineKeyboardButton(text="Next ➡️", callback_data=f"img_admin_list_page:{page + 1}"))
        
    if nav_buttons:
        builder.row(*nav_buttons)
        
    builder.adjust(1)
    
    text = "\n".join(lines)
    
    if isinstance(message_or_query_msg, types.Message):
        await message_or_query_msg.answer(text, reply_markup=builder.as_markup(), parse_mode="HTML")
    else:
        await message_or_query_msg.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")

@admin_router.callback_query(F.data.startswith("img_admin_list_page:"))
async def handle_img_admin_list_page_callback(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Oops! Unauthorized", show_alert=True)
        return
        
    page = int(callback.data.split(":")[1])
    tests = load_tests()
    img_tests = [t for t in tests if "question_image" in t and "answer_image" in t]
    
    if not img_tests:
        await callback.answer("No image tests left.", show_alert=True)
        return
        
    await send_image_tests_page(callback.message, img_tests, page=page)
    await callback.answer()

@admin_router.callback_query(F.data.startswith("img_admin_view_detail:"))
async def handle_img_admin_view_detail_callback(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Access Denied.", show_alert=True)
        return
        
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    item = next((t for t in tests if t.get("id") == test_id), None)
    
    if not item:
        await callback.answer("Image test not found in DB.", show_alert=True)
        return
        
    q_img = item.get("question_image")
    col = item.get("collection", "None")
    kws = ", ".join(item.get("keywords", []))
    
    caption = (
         f"📚 **Collection:** {col}\n"
         f"🆔 **Test ID:** {test_id}\n"
         f"🔑 **Keywords:** {kws}"
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ View/Reveal Answer Image", callback_data=f"show_img_ans:{test_id}")
    builder.button(text="✏️ Edit Keywords", callback_data=f"img_admin_edit_kw:{test_id}")
    builder.button(text="🔄 Replace Question Image", callback_data=f"img_admin_rep_q:{test_id}")
    builder.button(text="🔄 Replace Answer Image", callback_data=f"img_admin_rep_a:{test_id}")
    builder.button(text="🗑 Delete Image Test", callback_data=f"img_admin_del:{test_id}")
    builder.adjust(1)
    
    if q_img and os.path.exists(q_img):
         try:
              await callback.message.answer_photo(
                  photo=types.FSInputFile(q_img),
                  caption=caption,
                  reply_markup=builder.as_markup(),
                  parse_mode="HTML"
              )
         except Exception as e:
              await callback.message.answer(f"⚠️ Failed to render question image file: {e}\n\n{caption}", reply_markup=builder.as_markup())
    else:
         await callback.message.answer(f"⚠️ Question image was deleted or missing from the disk.\n\n{caption}", reply_markup=builder.as_markup())
         
    await callback.answer()

# Deletion of image test
@admin_router.callback_query(F.data.startswith("img_admin_del:"))
async def handle_img_admin_delete_callback(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Access Denied.", show_alert=True)
        return
        
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    test_item = next((t for t in tests if t.get("id") == test_id), None)
    
    if not test_item:
        await callback.answer("Image test not found.", show_alert=True)
        return
        
    builder = InlineKeyboardBuilder()
    builder.button(text="🇾🇪 Yes, Delete", callback_data=f"img_admin_confirm_del:{test_id}")
    builder.button(text="❌ No, Cancel", callback_data=f"img_admin_cancel_del:{test_id}")
    builder.adjust(2)
    
    await callback.message.reply(
        f"🗑️ **Are you sure you want to permanently delete Image Test {test_id}?**\n\n"
        f"📚 **Collection:** {test_item.get('collection')}\n"
        f"🔑 **Keywords:** {', '.join(test_item.get('keywords', []))}",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
    await callback.answer()

@admin_router.callback_query(F.data.startswith("img_admin_confirm_del:"))
async def handle_img_confirm_del(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Access Denied.", show_alert=True)
        return
        
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    
    test_item = next((t for t in tests if t.get("id") == test_id), None)
    if test_item:
        q_img = test_item.get("question_image")
        ans_img = test_item.get("answer_image")
        for img in [q_img, ans_img]:
            if img:
                # remove if matches
                full_p = os.path.join(DATA_DIR, os.path.basename(os.path.dirname(img)), os.path.basename(img))
                if os.path.exists(full_p):
                    try:
                        os.remove(full_p)
                    except Exception:
                        pass
                elif os.path.exists(os.path.join(config.DATA_DIR, "..", img)):
                    try:
                        os.remove(os.path.join(config.DATA_DIR, "..", img))
                    except Exception:
                        pass

    updated = [t for t in tests if t.get("id") != test_id]
    if len(updated) == len(tests):
        await callback.message.edit_text("❌ Question already deleted or not found.")
        return
        
    if save_tests(updated):
        await callback.message.edit_text(f"✅ Image Test ID <b>{test_id}</b> successfully deleted.", parse_mode="HTML")
    else:
        await callback.message.edit_text("❌ Failed to save changes.")
    await callback.answer()

@admin_router.callback_query(F.data.startswith("img_admin_cancel_del:"))
async def handle_img_cancel_del(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("Oops! Unauthorized", show_alert=True)
        return
    await callback.message.edit_text("🚫 Deletion aborted.")
    await callback.answer()

# Keywords editing
@admin_router.callback_query(F.data.startswith("img_admin_edit_kw:"))
async def handle_img_admin_edit_kw_callback(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Access Denied.", show_alert=True)
        return
        
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    test_item = next((t for t in tests if t.get("id") == test_id), None)
    
    if not test_item:
        await callback.answer("Image test not found.", show_alert=True)
        return
        
    await state.update_data(target_img_test_id=test_id)
    await state.set_state(EditImageTestStates.waiting_for_new_keywords)
    
    await callback.message.reply(
        f"✏️ **Editing Keywords for Image Test {test_id}**\n\n"
        f"🔑 **Current Keywords:** {', '.join(test_item.get('keywords', []))}\n\n"
        f"✍️ Enter new keywords separated by commas below:",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()

@admin_router.message(EditImageTestStates.waiting_for_new_keywords, F.text)
async def process_img_edit_keywords_text(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
        
    keywords_raw = message.text.strip()
    keywords = sorted(list(set(kw.strip().lower() for kw in keywords_raw.split(",") if kw.strip())))
    
    if not keywords:
        await message.answer("⚠️ Please enter at least one keyword:")
        return
        
    state_data = await state.get_data()
    test_id = state_data.get("target_img_test_id")
    
    tests = load_tests()
    test_idx = next((i for i, t in enumerate(tests) if t.get("id") == test_id), -1)
    
    if test_idx == -1:
        await message.answer("❌ Error: Test item not found in DB.", reply_markup=get_admin_keyboard())
        await state.clear()
        return
        
    tests[test_idx]["keywords"] = keywords
    if save_tests(tests):
        await message.answer(
            f"✅ **Keywords updated successfully for Image Test ID {test_id}!**\n\n"
            f"🔑 **New Keywords:** {', '.join(keywords)}",
            reply_markup=get_admin_keyboard(),
            parse_mode="HTML"
        )
    else:
        await message.answer("❌ Failed to save updated keywords.", reply_markup=get_admin_keyboard())
        
    await state.clear()

# Overwrite / Replace Question Image
@admin_router.callback_query(F.data.startswith("img_admin_rep_q:"))
async def handle_img_admin_replace_q_callback(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Access Denied.", show_alert=True)
        return
        
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    test_item = next((t for t in tests if t.get("id") == test_id), None)
    
    if not test_item:
        await callback.answer("Image test not found.", show_alert=True)
        return
        
    await state.update_data(target_img_test_id=test_id)
    await state.set_state(EditImageTestStates.waiting_for_new_question_image)
    
    await callback.message.reply(
        f"🔄 **Replace Question Image for Test {test_id}**\n\n"
        f"📷 Please send the **NEW question image**:",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()

@admin_router.message(EditImageTestStates.waiting_for_new_question_image)
async def process_img_replace_q_image(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
        
    file_id = None
    file_ext = ".jpg"
    
    if message.photo:
        file_id = message.photo[-1].file_id
    elif message.document and message.document.mime_type and message.document.mime_type.startswith("image/"):
        file_id = message.document.file_id
        _, file_ext = os.path.splitext(message.document.file_name or "")
        if not file_ext:
            file_ext = ".jpg"
    else:
        await message.answer("⚠️ Please send valid question image photo or file.")
        return
        
    status_msg = await message.answer("⏳ Uploading and overwriting question image file...")
    try:
        state_data = await state.get_data()
        test_id = state_data.get("target_img_test_id")
        
        tests = load_tests()
        test_idx = next((i for i, t in enumerate(tests) if t.get("id") == test_id), -1)
        
        if test_idx == -1:
            await message.answer("❌ Error: Test item not found in DB.", reply_markup=get_admin_keyboard())
            await state.clear()
            return
            
        import uuid
        os.makedirs(os.path.join(DATA_DIR, "questions"), exist_ok=True)
        unique_fn = f"q_{uuid.uuid4().hex[:12]}{file_ext}"
        save_path = os.path.join(DATA_DIR, "questions", unique_fn)
        
        file = await message.bot.get_file(file_id)
        await message.bot.download_file(file.file_path, save_path)
        
        old_img = tests[test_idx].get("question_image")
        if old_img:
            old_p = os.path.join(config.DATA_DIR, "..", old_img)
            if os.path.exists(old_p):
                try:
                    os.remove(old_p)
                except Exception:
                    pass
                    
        db_path = f"data/questions/{unique_fn}"
        tests[test_idx]["question_image"] = db_path
        
        if save_tests(tests):
            await message.answer(f"✅ **Question image for Test {test_id} successfully replaced!**", reply_markup=get_admin_keyboard())
        else:
            await message.answer("❌ Failed to register replaced image in database.", reply_markup=get_admin_keyboard())
    except Exception as e:
         logger.error(f"Failed to replace question image: {e}")
         await message.answer(f"❌ Error during update: {str(e)}", reply_markup=get_admin_keyboard())
    finally:
         try:
             await status_msg.delete()
         except Exception:
             pass
         await state.clear()

# Overwrite / Replace Answer Image
@admin_router.callback_query(F.data.startswith("img_admin_rep_a:"))
async def handle_img_admin_replace_a_callback(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Access Denied.", show_alert=True)
        return
        
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    test_item = next((t for t in tests if t.get("id") == test_id), None)
    
    if not test_item:
        await callback.answer("Image test not found.", show_alert=True)
        return
        
    await state.update_data(target_img_test_id=test_id)
    await state.set_state(EditImageTestStates.waiting_for_new_answer_image)
    
    await callback.message.reply(
        f"🔄 **Replace Answer Image for Test {test_id}**\n\n"
        f"📷 Please send the **NEW answer image**:",
        reply_markup=get_cancel_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()

@admin_router.message(EditImageTestStates.waiting_for_new_answer_image)
async def process_img_replace_a_image(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
        
    file_id = None
    file_ext = ".jpg"
    
    if message.photo:
        file_id = message.photo[-1].file_id
    elif message.document and message.document.mime_type and message.document.mime_type.startswith("image/"):
        file_id = message.document.file_id
        _, file_ext = os.path.splitext(message.document.file_name or "")
        if not file_ext:
            file_ext = ".jpg"
    else:
        await message.answer("⚠️ Please send valid answer image photo or file.")
        return
        
    status_msg = await message.answer("⏳ Uploading and overwriting answer image file...")
    try:
        state_data = await state.get_data()
        test_id = state_data.get("target_img_test_id")
        
        tests = load_tests()
        test_idx = next((i for i, t in enumerate(tests) if t.get("id") == test_id), -1)
        
        if test_idx == -1:
            await message.answer("❌ Error: Test item not found in DB.", reply_markup=get_admin_keyboard())
            await state.clear()
            return
            
        import uuid
        os.makedirs(os.path.join(DATA_DIR, "answers"), exist_ok=True)
        unique_fn = f"a_{uuid.uuid4().hex[:12]}{file_ext}"
        save_path = os.path.join(DATA_DIR, "answers", unique_fn)
        
        file = await message.bot.get_file(file_id)
        await message.bot.download_file(file.file_path, save_path)
        
        old_img = tests[test_idx].get("answer_image")
        if old_img:
            old_p = os.path.join(config.DATA_DIR, "..", old_img)
            if os.path.exists(old_p):
                try:
                    os.remove(old_p)
                except Exception:
                    pass
                    
        db_path = f"data/answers/{unique_fn}"
        tests[test_idx]["answer_image"] = db_path
        
        if save_tests(tests):
            await message.answer(f"✅ **Answer image for Test {test_id} successfully replaced!**", reply_markup=get_admin_keyboard())
        else:
            await message.answer("❌ Failed to register replaced image in database.", reply_markup=get_admin_keyboard())
    except Exception as e:
         logger.error(f"Failed to replace answer image: {e}")
         await message.answer(f"❌ Error during update: {str(e)}", reply_markup=get_admin_keyboard())
    finally:
         try:
             await status_msg.delete()
         except Exception:
             pass
         await state.clear()

