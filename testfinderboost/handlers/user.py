import logging
import os
from aiogram import Router, types, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import InlineKeyboardBuilder

from utils.search import search_best_match, load_tests, load_settings
import config

logger = logging.getLogger(__name__)
user_router = Router(name="user_handlers")

@user_router.message(CommandStart())
async def cmd_start(message: types.Message):
    """
    Handles the /start command. Welcomes and guides the user.
    """
    welcome_text = (
        "👋 **Welcome to the Test Finder Bot!**\n\n"
        "I store a large set of test questions and answers. "
        "Just send me any word, phrase, sentence, or part of a question, "
        "and I will instantly find and return the correct answer! 🎉\n\n"
        "🌐 **Supported Languages:** English, O'zbek tili, Русский язык.\n\n"
        "🚀 Put me to the test! Send a question or use `/help` to see more tips."
    )
    await message.answer(welcome_text, parse_mode="HTML")

@user_router.message(Command("help"))
async def cmd_help(message: types.Message):
    """
    Handles the /help command. Explains search mechanics.
    """
    help_text = (
        "💡 **How to search for answers:**\n\n"
        "1️⃣ **Word or part of a question:** Send any terms from your test. For example, search `Mona Lisa` or `capital of France`.\n"
        "2️⃣ **Typo Tolerance:** Don't worry about spelling! Our fuzzy matching engine understands queries like `monaliza` or `capitla of franc`.\n"
        "3️⃣ **Automatic Multilinguality:** You can search questions in Uzbek, Russian, or English.\n\n"
        "📋 **Useful commands:**\n"
        "• `/start` - Start/Restart the bot interaction\n"
        "• `/help` - Show search instructions and guidelines\n"
        "• `/stats` - View the current size of the test database"
    )
    await message.answer(help_text, parse_mode="HTML")

@user_router.message(Command("stats"))
async def cmd_stats_user(message: types.Message):
    """
    Standard user stats inquiry command. Shows total number of questions.
    """
    tests = load_tests()
    total_count = len(tests)
    await message.answer(
        f"📊 **Database Stats**\n\n"
        f"• Total registered questions: <b>{total_count}</b>\n"
        f"• Ready to answer instantly: <b>100%</b>",
        parse_mode="HTML"
    )

@user_router.message(Command("collections"))
@user_router.message(Command("filter"))
async def cmd_collections(message: types.Message, state: FSMContext):
    """
    Shows available list of collections to allow the user to filter search results.
    """
    tests = load_tests()
    collections = sorted(list(set(t.get("collection") for t in tests if t.get("collection"))))
    
    if not collections:
        await message.answer("📚 No collections have been imported yet. Standard global search is active.")
        return
        
    builder = InlineKeyboardBuilder()
    for idx, col in enumerate(collections):
        builder.button(text=f"📚 {col}", callback_data=f"select_col:idx:{idx}")
        
    builder.button(text="🌐 All Collections (Reset Filter)", callback_data="select_col:all")
    builder.adjust(1)
    
    current_data = await state.get_data()
    selected = current_data.get("selected_collection", "All") or "All"
    
    await message.answer(
        f"🔍 **Select a collection to filter your searches:**\n\n"
        f"📌 Current filter: <b>{selected}</b>",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )

@user_router.callback_query(F.data.startswith("select_col:"))
async def handle_select_collection(callback: types.CallbackQuery, state: FSMContext):
    data_parts = callback.data.split(":")
    action = data_parts[1]
    
    tests = load_tests()
    collections = sorted(list(set(t.get("collection") for t in tests if t.get("collection"))))
    
    if action == "all":
        await state.update_data(selected_collection=None)
        await callback.message.edit_text("🌐 Filter reset. Searching across **all collections**.", parse_mode="HTML")
    elif action == "idx":
        idx = int(data_parts[2])
        if 0 <= idx < len(collections):
            selected = collections[idx]
            await state.update_data(selected_collection=selected)
            await callback.message.edit_text(f"📚 Filter active: <b>{selected}</b>\n\nAll subsequent searches will be performed within this collection.", parse_mode="HTML")
        else:
            await callback.answer("Collection index out of range.", show_alert=True)
            
    await callback.answer()

@user_router.callback_query(F.data.startswith("user_show_answer:"))
async def handle_click_show_answer(callback: types.CallbackQuery):
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    test_item = next((t for t in tests if t.get("id") == test_id), None)
    
    if not test_item:
        await callback.answer("Question not found.", show_alert=True)
        return
        
    ans = test_item.get("answer", "Not set / available")
    orig_text = callback.message.text or callback.message.caption or ""
    
    # We replace "🎯 Answer: 🤫 Hidden" with actual answer
    if "🎯 Answer: 🤫 Hidden" in orig_text:
        new_text = orig_text.replace("🎯 Answer: 🤫 Hidden", f"🎯 Answer: {ans}")
    else:
        new_text = orig_text + f"\n\n🎯 Answer: {ans}"
        
    # Rebuild markup without the show_answer button
    new_markup = None
    if callback.message.reply_markup:
        builder = InlineKeyboardBuilder()
        has_buttons = False
        for row in callback.message.reply_markup.inline_keyboard:
            for btn in row:
                if not btn.callback_data.startswith("user_show_answer:"):
                    builder.button(text=btn.text, callback_data=btn.callback_data)
                    has_buttons = True
        builder.adjust(1)
        new_markup = builder.as_markup() if has_buttons else None
        
    if callback.message.photo:
        await callback.message.edit_caption(caption=new_text, reply_markup=new_markup)
    else:
        await callback.message.edit_text(text=new_text, reply_markup=new_markup)
        
    await callback.answer("Answer revealed! 🎯")


@user_router.callback_query(F.data.startswith("show_img_ans:"))
async def handle_show_image_answer(callback: types.CallbackQuery):
    test_id = int(callback.data.split(":")[1])
    tests = load_tests()
    test_item = next((t for t in tests if t.get("id") == test_id), None)
    
    if not test_item:
        await callback.answer("Image test not found in database.", show_alert=True)
        return
        
    ans_img = test_item.get("answer_image")
    if not ans_img or not os.path.exists(ans_img):
        await callback.answer("⚠️ Warning: Answer image file not found on the server.", show_alert=True)
        return
        
    # Rebuild markup without the 'Show Answer' button
    new_markup = None
    if callback.message.reply_markup:
        builder = InlineKeyboardBuilder()
        has_buttons = False
        for row in callback.message.reply_markup.inline_keyboard:
            for btn in row:
                if not btn.callback_data.startswith("show_img_ans:"):
                    builder.button(text=btn.text, callback_data=btn.callback_data)
                    has_buttons = True
        builder.adjust(1)
        new_markup = builder.as_markup() if has_buttons else None
        
    try:
        await callback.message.edit_reply_markup(reply_markup=new_markup)
    except Exception as e:
        logger.error(f"Failed to edit markup: {e}")
        
    try:
        photo_file = types.FSInputFile(ans_img)
        await callback.message.reply_photo(photo=photo_file, caption="✅ Answer")
    except Exception as e:
        logger.error(f"Failed to send answer photo {ans_img}: {e}")
        await callback.message.answer("❌ Failed to load and send answer image.")
        
    await callback.answer()


@user_router.message(F.text)
async def handle_search_query(message: types.Message, state: FSMContext):
    """
    Handles all incoming textual search queries. Searches the JSON database
    using exact, substring, and RapidFuzz scoring. Supports collection filter.
    """
    query = message.text.strip()
    if not query:
        return

    # Log search inquiry for audit
    logger.info(f"User {message.from_user.id} ({message.from_user.username}) searching: '{query}'")

    # Get active collection filter if any
    state_data = await state.get_data()
    selected_collection = state_data.get("selected_collection")

    # Perform intelligent search
    best_match, score = search_best_match(query, threshold=60.0, collection=selected_collection)

    if best_match:
        # Check if it's an image-based test
        is_image_test = "question_image" in best_match and "answer_image" in best_match
        
        if is_image_test:
            q_img = best_match.get("question_image")
            ans_img = best_match.get("answer_image")
            col = best_match.get("collection", "None")
            test_id = best_match.get("id")
            
            caption_q = f"📚 Collection: {col}\n🆔 Test ID: {test_id}"
            
            settings = load_settings()
            show_auto = settings.get("show_answer_automatically", True)
            
            is_admin_user = message.from_user.id in config.ADMIN_IDS
            
            markup = None
            if not show_auto:
                builder = InlineKeyboardBuilder()
                builder.button(text="✅ Show Answer", callback_data=f"show_img_ans:{test_id}")
                if is_admin_user:
                    builder.button(text="✏️ Edit Keywords", callback_data=f"img_admin_edit_kw:{test_id}")
                    builder.button(text="🔄 Replace Question Image", callback_data=f"img_admin_rep_q:{test_id}")
                    builder.button(text="🔄 Replace Answer Image", callback_data=f"img_admin_rep_a:{test_id}")
                    builder.button(text="🗑 Delete Image Test", callback_data=f"img_admin_del:{test_id}")
                builder.adjust(1)
                markup = builder.as_markup()
            elif is_admin_user:
                builder = InlineKeyboardBuilder()
                builder.button(text="✏️ Edit Keywords", callback_data=f"img_admin_edit_kw:{test_id}")
                builder.button(text="🔄 Replace Question Image", callback_data=f"img_admin_rep_q:{test_id}")
                builder.button(text="🔄 Replace Answer Image", callback_data=f"img_admin_rep_a:{test_id}")
                builder.button(text="🗑 Delete Image Test", callback_data=f"img_admin_del:{test_id}")
                builder.adjust(1)
                markup = builder.as_markup()

            if q_img and os.path.exists(q_img):
                try:
                    await message.answer_photo(
                        photo=types.FSInputFile(q_img),
                        caption=caption_q,
                        reply_markup=markup,
                        parse_mode="HTML"
                    )
                except Exception as e:
                    logger.error(f"Failed to send question image {q_img}: {e}")
                    await message.answer(f"⚠️ Failed to send question image.\n\n{caption_q}", reply_markup=markup)
            else:
                logger.warning(f"Question image missing or deleted on disk: {q_img}")
                await message.answer(f"⚠️ Question image file is missing from the disk.\n\n{caption_q}", reply_markup=markup)
                
            if show_auto:
                if ans_img and os.path.exists(ans_img):
                    try:
                        await message.answer_photo(
                            photo=types.FSInputFile(ans_img),
                            caption="✅ Answer"
                        )
                    except Exception as e:
                        logger.error(f"Failed to send answer image {ans_img}: {e}")
                        await message.answer("⚠️ Failed to send answer image.")
                else:
                    logger.warning(f"Answer image missing or deleted on disk: {ans_img}")
                    await message.answer("⚠️ Answer image file is missing from the disk.")
            return

        # Check if page image exists
        img_path = best_match.get("image")
        if img_path and os.path.exists(img_path):
            try:
                photo_file = types.FSInputFile(img_path)
                await message.answer_photo(photo=photo_file)
            except Exception as e:
                logger.error(f"Failed to send image {img_path}: {e}")

        # Build response lines
        ans_lines = [
            "✅ Match found\n"
        ]
        if best_match.get("collection"):
            ans_lines.append(f"📚 Collection: {best_match.get('collection')}")
            
        ans_lines.append(f"📝 Question: {best_match['question']}")

        # Decide if answer should be hidden for practicing / collections
        is_hidden = False
        if best_match.get("collection") and best_match.get("answer"):
            is_hidden = True

        markup = None
        if is_hidden:
            ans_lines.append("🎯 Answer: 🤫 Hidden")
            builder = InlineKeyboardBuilder()
            builder.button(text="✅ Show Answer", callback_data=f"user_show_answer:{best_match['id']}")
            markup = builder.as_markup()
        else:
            ans = best_match.get("answer")
            if ans:
                ans_lines.append(f"🎯 Answer: {ans}")
            else:
                ans_lines.append("🎯 Answer: Not set / available")

        # Admin management buttons
        is_admin_user = message.from_user.id in config.ADMIN_IDS
        if is_admin_user:
            if not markup:
                builder = InlineKeyboardBuilder()
            else:
                builder = InlineKeyboardBuilder.from_markup(markup)
                
            has_ans = bool(best_match.get("answer"))
            ans_label = "✏️ Edit Answer" if has_ans else "➕ Set Answer"
            builder.button(text=ans_label, callback_data=f"admin_act_set_ans:{best_match['id']}")
            builder.button(text="🗑 Delete Question", callback_data=f"admin_act_del_q:{best_match['id']}")
            builder.button(text="📄 View Question", callback_data=f"admin_act_view_q:{best_match['id']}")
            builder.adjust(1)
            markup = builder.as_markup()

        response_text = "\n".join(ans_lines)
        logger.debug(f"Search match succeeded with score {score:.1f}%")
        await message.answer(response_text, reply_markup=markup)
    else:
        # Default fallback instruction specified in requirements
        fail_text = (
            "❌ No matching question found.\n\n"
            "Try sending a larger part of the question."
        )
        logger.debug(f"Search match failed. Best score was {score:.1f}%")
        await message.answer(fail_text)
