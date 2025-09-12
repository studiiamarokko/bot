import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler,
    MessageHandler, CallbackQueryHandler,
    filters, ContextTypes
)
import asyncio
from datetime import datetime
from aiohttp import web

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = "8483451914:AAHOzlfegIx8R9BwmbjrBnX5pxtPAn2doHo"
CHAT_ID = -4930131396  # Чат для регистраций
PORT = int(os.getenv('PORT', 8000))
WEBHOOK_URL = os.getenv('WEBHOOK_URL', 'https://your-marokko-bot-url.onrender.com')

user_responses = {}

class MarokkoMasterClassBot:
    def __init__(self):
        self.application = Application.builder().token(BOT_TOKEN).build()
        self.setup_handlers()

    def setup_handlers(self):
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("help", self.help_command))
        self.application.add_handler(CommandHandler("webhook_info", self.webhook_info_command))
        self.application.add_handler(CallbackQueryHandler(self.button_callback))
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        user_responses[user_id] = {
            'stage': 'ask_name',
            'data': {},
            'timestamp': datetime.now()
        }
        
        welcome_message = (
            "👋 Вітаємо! Ви хочете зареєструватися на безкоштовний офлайн майстер-клас\n"
            "🎨 з декоративної штукатурки від студії «Marokko».\n\n"
            "📝 Залиште свої дані для реєстрації:\n\n"
            "👤 Напишіть, будь ласка, ваше ім'я:"
        )
        
        await update.message.reply_text(welcome_message)

    async def webhook_info_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            webhook_info = await context.bot.get_webhook_info()
            info_text = (
                f"🔗 **Webhook Info:**\n"
                f"URL: `{webhook_info.url}`\n"
                f"Has Custom Certificate: {webhook_info.has_custom_certificate}\n"
                f"Pending Update Count: {webhook_info.pending_update_count}\n"
                f"Last Error Date: {webhook_info.last_error_date}\n"
                f"Last Error Message: {webhook_info.last_error_message}\n"
                f"Max Connections: {webhook_info.max_connections}"
            )
            await update.message.reply_text(info_text, parse_mode='Markdown')
        except Exception as e:
            await update.message.reply_text(f"Error getting webhook info: {e}")

    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "📋 Для реєстрації на майстер-клас надішліть /start\n"
            "🎨 Просто відповідайте на запитання, що з'являться.\n"
            "📞 По кнопках обирайте варіанти."
        )

    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        text = update.message.text.strip()
        
        logger.info(f"Processing message from user {user_id}: {text}")

        if user_id not in user_responses:
            await update.message.reply_text("Будь ласка, надішліть /start щоб почати реєстрацію.")
            return

        stage = user_responses[user_id]['stage']
        data = user_responses[user_id]['data']

        if stage == 'ask_name':
            data['name'] = text
            user_responses[user_id]['stage'] = 'ask_phone'
            await update.message.reply_text("📞 Вкажіть ваш контактний номер телефону:")

        elif stage == 'ask_phone':
            data['phone'] = text
            user_responses[user_id]['stage'] = 'ask_position'
            await update.message.reply_text("💼 Вкажіть вашу посаду або напрямок діяльності:")

        elif stage == 'ask_position':
            data['position'] = text
            user_responses[user_id]['stage'] = 'ask_confirmation'
            
            # Показываем информацию и просим подтверждение
            confirmation_message = (
                "✅ **ПІДТВЕРДЖЕННЯ УЧАСТІ**\n\n"
                f"👤 **Ім'я:** {data.get('name', '-')}\n"
                f"📞 **Телефон:** {data.get('phone', '-')}\n"
                f"💼 **Посада:** {data.get('position', '-')}\n\n"
                "🎨 **Майстер-клас з декоративної штукатурки**\n"
                "📅 **Дата:** 27.09.2025 о 10:00\n"
                "📍 **Адреса:** Кропивницький, вул. Чміленка 24б\n\n"
                "Підтвердіть вашу участь:"
            )
            
            keyboard = [
                [InlineKeyboardButton("✅ Підтверджую участь", callback_data="confirm_participation")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(
                confirmation_message, 
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )

    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        user_id = query.from_user.id
        data = query.data
        
        logger.info(f"CALLBACK QUERY - Button clicked by user {user_id}: {data}")
        
        # Answer the callback query FIRST to stop loading animation
        try:
            await query.answer()
            logger.info(f"CALLBACK QUERY - Successfully answered callback for user {user_id}")
        except Exception as e:
            logger.error(f"CALLBACK QUERY - Error answering callback: {e}")
            return

        if user_id not in user_responses:
            logger.warning(f"CALLBACK QUERY - User {user_id} not found in user_responses")
            try:
                await query.edit_message_text("Сесія втрачена. Почніть заново /start.")
            except Exception as e:
                logger.error(f"CALLBACK QUERY - Error editing message: {e}")
            return

        if data == "confirm_participation":
            logger.info(f"CALLBACK QUERY - User {user_id} confirming participation")
            
            try:
                # Отправляем данные в чат
                await self.send_registration_from_callback(query, context, user_id)
                
                # Показываем сообщение о подписке
                await self.show_subscription_message(query, context)
                
                # Удаляем пользователя из responses
                del user_responses[user_id]
                
                logger.info(f"CALLBACK QUERY - Successfully processed registration for user {user_id}")
                
            except Exception as e:
                logger.error(f"CALLBACK QUERY - Error processing registration: {e}")
                await query.edit_message_text("❌ Помилка реєстрації. Спробуйте пізніше.")

    async def send_registration_from_callback(self, query, context: ContextTypes.DEFAULT_TYPE, user_id: int):
        """Send registration when called from callback query"""
        data = user_responses[user_id]['data']
        
        message = (
            "🎨 **НОВА РЕЄСТРАЦІЯ НА МАЙСТЕР-КЛАС**\n\n"
            f"👤 **Ім'я:** {data.get('name', '-')}\n"
            f"📞 **Телефон:** {data.get('phone', '-')}\n"
            f"💼 **Посада/Напрямок:** {data.get('position', '-')}\n\n"
            "📅 **Майстер-клас:** 27.09.2025 о 10:00\n"
            "📍 **Місце:** Кропивницький, вул. Чміленка 24б\n"
            "✅ **Статус:** Підтверджено\n\n"
            "────────────────────────\n"
            "🏛️ **Студія «Marokko»**"
        )

        await context.bot.send_message(CHAT_ID, message, parse_mode='Markdown')

    async def show_subscription_message(self, query, context: ContextTypes.DEFAULT_TYPE):
        """Show subscription message after successful registration"""
        
        subscription_message = (
            "🎉 **ДЯКУЄМО ЗА РЕЄСТРАЦІЮ!**\n\n"
            "✅ Ви успішно зареєстровані на майстер-клас!\n\n"
            "📢 **Підпишіться на закритий чат**, де буде оновлюватись актуальна інформація про:\n"
            "🎨 Заходи (МК/навчання)\n"
            "🎁 Бонуси та вигідні пропозиції\n"
            "📰 Новини від студії «Marokko»\n\n"
            "👇 Натисніть кнопку для підписки:"
        )
        
        keyboard = [
            [InlineKeyboardButton("📢 Підписатись на канал", url="https://t.me/+xDPtRPACN0lkZGQy")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            subscription_message,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )

    async def run_polling(self):
        """Alternative method - use polling instead of webhooks"""
        # Initialize the application
        await self.application.initialize()
        await self.application.start()
        
        # Delete webhook to switch to polling
        try:
            await self.application.bot.delete_webhook(drop_pending_updates=True)
            logger.info("Deleted webhook, switching to polling")
        except Exception as e:
            logger.error(f"Error deleting webhook: {e}")
        
        logger.info("Marokko Master Class Bot запущено на polling")
        
        # Start polling
        await self.application.updater.start_polling(
            timeout=30,
            bootstrap_retries=-1,  # Infinite retries
            drop_pending_updates=True
        )
        
        # Keep running
        try:
            while True:
                await asyncio.sleep(3600)
        except KeyboardInterrupt:
            logger.info("Bot stopped")
        finally:
            await self.application.updater.stop()
            await self.application.stop()
            await self.application.shutdown()

    async def run_webhook(self):
        # Initialize the application first
        await self.application.initialize()
        await self.application.start()
        
        app = web.Application()

        async def handle_post(request):
            try:
                data = await request.json()
                logger.info(f"Received webhook data: {data}")
                
                # Enhanced logging for callback queries
                if 'callback_query' in data:
                    logger.info(f"WEBHOOK - Callback query detected: {data['callback_query']}")
                elif 'message' in data:
                    logger.info(f"WEBHOOK - Regular message detected: {data['message']}")
                else:
                    logger.warning(f"WEBHOOK - Unknown update type: {list(data.keys())}")
                
                update = Update.de_json(data, self.application.bot)
                
                if update is None:
                    logger.error("WEBHOOK - Failed to parse update from JSON")
                    return web.Response(text="ERROR: Failed to parse update", status=400)
                
                logger.info(f"WEBHOOK - Successfully parsed update: {update.update_id}")
                
                # Process the update through the application
                await self.application.process_update(update)
                logger.info(f"WEBHOOK - Successfully processed update: {update.update_id}")
                
                return web.Response(text="OK")
            except Exception as e:
                logger.error(f"WEBHOOK - Error processing webhook: {e}", exc_info=True)
                return web.Response(text="ERROR", status=500)

        async def handle_get(request):
            return web.Response(text="Marokko Master Class Bot працює")

        async def handle_health(request):
            return web.Response(text="OK")

        # Uptime endpoint for monitoring
        async def handle_uptime(request):
            uptime_data = {
                "status": "ok",
                "timestamp": datetime.now().isoformat(),
                "service": "Marokko Master Class Bot"
            }
            return web.json_response(uptime_data)

        app.router.add_post('/webhook', handle_post)
        app.router.add_get('/webhook', handle_get)
        app.router.add_get('/health', handle_health)
        app.router.add_get('/uptime', handle_uptime)
        app.router.add_get('/', handle_health)  # For UptimeRobot

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, '0.0.0.0', PORT)
        await site.start()

        webhook_url = f"{WEBHOOK_URL}/webhook"
        
        # Set webhook with better error handling and forced reset
        try:
            # First, delete any existing webhook
            await self.application.bot.delete_webhook(drop_pending_updates=True)
            logger.info("Deleted existing webhook")
            
            # Wait a moment
            await asyncio.sleep(2)
            
            # Set the new webhook with increased timeout
            result = await self.application.bot.set_webhook(
                url=webhook_url,
                drop_pending_updates=True,
                max_connections=20,  # Уменьшено для стабильности
                allowed_updates=["message", "callback_query"],
                connect_timeout=30.0,
                read_timeout=30.0,
                write_timeout=30.0
            )
            logger.info(f"Webhook встановлено: {webhook_url}, result: {result}")
            
            # Verify webhook was set
            webhook_info = await self.application.bot.get_webhook_info()
            logger.info(f"Webhook verification: {webhook_info}")
            
        except Exception as e:
            logger.error(f"Error setting webhook: {e}")
            raise
        
        logger.info("Marokko Master Class Bot запущено на webhook")

        # Keep running
        try:
            while True:
                await asyncio.sleep(3600)
        except KeyboardInterrupt:
            logger.info("Bot stopped")
        finally:
            await self.application.stop()
            await self.application.shutdown()

async def main():
    bot = MarokkoMasterClassBot()
    
    # Try webhook first, fallback to polling
    use_polling = os.getenv('USE_POLLING', 'false').lower() == 'true'
    
    if use_polling:
        logger.info("Starting bot in POLLING mode")
        await bot.run_polling()
    else:
        logger.info("Starting bot in WEBHOOK mode")
        try:
            await bot.run_webhook()
        except Exception as e:
            logger.error(f"Webhook failed: {e}, falling back to polling")
            await bot.run_polling()

if __name__ == '__main__':
    asyncio.run(main())
