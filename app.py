






from flask import Flask, render_template, request, jsonify, redirect, url_for, session, make_response
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message
from dotenv import load_dotenv
from deep_translator import GoogleTranslator
from langdetect import detect as detect_language
from urllib.parse import urlparse
from indian_facts import check_indian_facts, get_credibility_boost, fetch_and_store_current_affairs
from source_credibility import get_source_credibility, FACT_CHECK_SOURCES, suggest_fact_checkers
from scam_patterns import detect_scam_patterns
from quiz_data import get_quiz_questions
from groq import Groq
from authlib.integrations.flask_client import OAuth
import psycopg2
import psycopg2.extras
import pickle, os, requests, json, uuid, secrets, re, time
from bs4 import BeautifulSoup
from datetime import datetime

# ── PDF ──────────────────────────────────────────────────────────────────────
from fpdf import FPDF
import io

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY')
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


SHOW_HIDDEN_FEATURES = False   # True karega to Bulk/Compare/Clickbait wapas dikhenge

@app.context_processor
def inject_flags():
    return {"show_hidden_features": SHOW_HIDDEN_FEATURES}

# ── FLASK-MAIL CONFIG (Gmail SMTP – FREE) ─────────────────────────────────────
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_APP_PASSWORD')
app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_USERNAME')
mail = Mail(app)

# ── MODEL LOADING (safe fallback if pkl corrupted) ───────────────────────────
try:
    with open('model.pkl', 'rb') as f:
        model = pickle.load(f)
    print("✅ model.pkl loaded successfully")
except Exception as e:
    print(f"⚠️  model.pkl load failed ({e}), building fallback model...")
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline, FeatureUnion
    import re as _re

    def _clean(text):
        if not isinstance(text, str): return ""
        text = _re.sub(r'http\S+|<[^>]+>', ' ', text)
        text = _re.sub(r'[^\w\s\u0900-\u097F]', ' ', text)
        return _re.sub(r'\s+', ' ', text).strip().lower()

    _REAL = [
        "narendra modi is the prime minister of india",
        "chandrayaan 3 landed on moon south pole successfully",
        "india won t20 world cup 2024 defeating south africa",
        "rcb won ipl 2025 championship title",
        "operation sindoor india military operation 2025",
        "ram mandir inaugurated ayodhya january 2024",
        "neeraj chopra silver medal paris olympics 2024",
        "india gdp fifth largest economy world",
        "chandrayaan 3 ne chand par landing ki",
        "india ne t20 world cup 2024 jeeta",
        "modi ji pradhan mantri hain bharat ke",
        "rcb ne ipl 2025 jita",
        "operation sindoor india ki military operation thi",
        "bharat ki jansankhya 1 arab 44 crore hai",
        "gst 1 july 2017 ko lagu hua",
        "article 370 hataya gaya 2019 mein",
        "droupadi murmu president of india since 2022",
        "isro chandrayaan mission successful moon landing",
        "india 28 states 8 union territories",
        "pm kisan yojana farmers 6000 rupees annually",
    ]
    _FAKE = [
        "modi fled country went to pakistan secret sources",
        "free recharge for all indians government scheme register now",
        "whatsapp banned india next week government order",
        "5g towers spreading coronavirus proven research",
        "bill gates microchipped indians covid vaccines",
        "india secretly sold states to china",
        "rbi ran out of gold reserves hidden crisis",



