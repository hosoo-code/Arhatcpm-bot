import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app import app
from telegram_webhook import register_telegram_routes
register_telegram_routes(app)
