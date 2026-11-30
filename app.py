import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types
import urllib.request
import urllib.parse
import urllib.error
import requests
import json
import hashlib
import datetime
import uuid
import base64
import re
import os
import io
import wave0
import numpy as np
import qrcode
from bs4 import BeautifulSoup
from youtube_transcript_api import YouTubeTranscriptApi
from pypdf import PdfReader
from docx import Document
from pptx import Presentation
from pptx.util import Pt
from openpyxl import Workbook
from gtts import gTTS

# ================= ตั้งค่าหลักเจ้าของระบบ (Owner Config) =================
OWNER_USERNAME = "Godchad"
OWNER_PASSWORD = "Godchad0110"
DEFAULT_GEMINI_KEY = "AQ.Ab8RN6LeOc-uPvMHBDXWacNSvlSGrV3b2LqVIpEuEw7Sl2ZdcA"
DEFAULT_GROQ_KEY = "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"
DB_FILE = "users_db.json"
CHATS_DB_FILE = "chats_db.json"
PAYMENT_CONFIG_FILE = "payment_config.json"
SLIPS_DB_FILE = "slips_db.json"
ACCESS_LOGS_FILE = "access_logs.json"
# =====================================================================

st.set_page_config(page_title="Omni-Core Studio v9.0 | Live Telemetry Rider OS", page_icon="⚡", layout="wide")
import base64 as _b64, io as _io
from PIL import Image as _PILImg, ImageDraw as _PILDraw

def _make_app_store_icon_b64():
    img = _PILImg.new("RGBA", (512, 512), (10, 15, 30, 255))
    draw = _PILDraw.Draw(img)
    # ไล่เฉดกรอบและวงแหวนพลังงานไซเบอร์
    draw.rounded_rectangle([24, 24, 488, 488], radius=110, fill=(15, 23, 42, 255), outline=(56, 189, 248, 255), width=14)
    draw.ellipse([96, 96, 416, 416], outline=(250, 204, 21, 255), width=12)
    # สัญลักษณ์สายฟ้าพลังไรเดอร์ตรงกลาง
    bolt = [(275, 110), (175, 270), (255, 270), (235, 402), (340, 235), (260, 235)]
    draw.polygon(bolt, fill=(56, 189, 248, 255))
    buf = _io.BytesIO()
    img.save(buf, format="PNG")
    return _b64.b64encode(buf.getvalue()).decode("ascii")

_ICON_B64 = _make_app_store_icon_b64()
_MANIFEST_B64 = _b64.b64encode(f'{{"name":"Omni-Core Studio","short_name":"Omni-Core","display":"standalone","background_color":"#0a0f1e","theme_color":"#0a0f1e","icons":[{{"src":"data:image/png;base64,{_ICON_B64}","sizes":"512x512","type":"image/png"}}]}}'.encode("utf-8")).decode("ascii")

st.markdown(f"""
<link rel="apple-touch-icon" sizes="512x512" href="data:image/png;base64,{_ICON_B64}">
<link rel="icon" type="image/png" href="data:image/png;base64,{_ICON_B64}">
<link rel="manifest" href="data:application/manifest+json;base64,{_MANIFEST_B64}">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Omni-Core">
""", unsafe_allow_html=True)

# ================= ระบบสร้าง PromptPay QR Code มาตรฐาน EMVCo =================
def crc16_ccitt(data: bytes) -> str:
    crc = 0xFFFF
    for byte in data:
        crc ^= (byte << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return f"{crc:04X}"

def generate_promptpay_payload(target_id: str, amount: float) -> str:
    clean_id = re.sub(r"[^0-9]", "", target_id)
    if len(clean_id) == 10 and clean_id.startswith("0"):
        acc_type = "01"
        acc_val = "0066" + clean_id[1:]
    elif len(clean_id) == 13:
        acc_type = "02"
        acc_val = clean_id
    else:
        acc_type = "03"
        acc_val = clean_id
    merchant_info = f"0016A000000677010111{acc_type}{len(acc_val):02d}{acc_val}"
    amt_str = f"{amount:.2f}"
    payload = (
        "000201"
        "010212"
        f"29{len(merchant_info):02d}{merchant_info}"
        "5303764"
        f"54{len(amt_str):02d}{amt_str}"
        "5802TH"
        "6304"
    )
    return payload + crc16_ccitt(payload.encode("ascii"))

def make_promptpay_qr_bytes(target_id: str, amount: float) -> bytes:
    payload = generate_promptpay_payload(target_id, amount)
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

# ================= ระบบจัดการฐานข้อมูล JSON & Live Access Telemetry =================
def load_json_file(path, default_val=None):
    if default_val is None:
        default_val = {}
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(default_val, f)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json_file(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def log_member_activity(username: str, action: str, provider: str = "Direct"):
    logs = load_json_file(ACCESS_LOGS_FILE, [])
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logs.append({
        "id": str(uuid.uuid4())[:8],
        "username": username,
        "action": action,
        "provider": provider,
        "timestamp": now_str
    })
    # เก็บประวัติล่าสุด 200 รายการ
    save_json_file(ACCESS_LOGS_FILE, logs[-200:])

def load_payment_config():
    return load_json_file(PAYMENT_CONFIG_FILE, {
        "promptpay_id": "0812345678",
        "account_name": "เจ้าของระบบ Omni-Core Studio",
        "bank_note": "สแกน QR Code ด้านบนด้วยแอปธนาคารใดก็ได้ ยอดเงินจะขึ้นอัตโนมัติ"
    })

def load_users_db():
    return load_json_file(DB_FILE)

def save_users_db(db):
    save_json_file(DB_FILE, db)

def get_user_chats(username):
    all_chats = load_json_file(CHATS_DB_FILE)
    if username not in all_chats or not all_chats[username]:
        first_id = str(uuid.uuid4())[:8]
        all_chats[username] = {
            first_id: {
                "title": "💬 แชทใหม่ (New Chat)",
                "created_at": datetime.datetime.now().isoformat(),
                "messages": []
            }
        }
        save_json_file(CHATS_DB_FILE, all_chats)
    return all_chats[username]

def create_new_chat(username):
    all_chats = load_json_file(CHATS_DB_FILE)
    if username not in all_chats:
        all_chats[username] = {}
    new_id = str(uuid.uuid4())[:8]
    all_chats[username][new_id] = {
        "title": f"💬 แชทใหม่ #{len(all_chats[username]) + 1}",
        "created_at": datetime.datetime.now().isoformat(),
        "messages": []
    }
    save_json_file(CHATS_DB_FILE, all_chats)
    return new_id

def save_chat_messages(username, chat_id, messages):
    all_chats = load_json_file(CHATS_DB_FILE)
    if username not in all_chats:
        all_chats[username] = {}
    if chat_id not in all_chats[username]:
        all_chats[username][chat_id] = {"title": "💬 แชทใหม่", "created_at": datetime.datetime.now().isoformat(), "messages": []}
    all_chats[username][chat_id]["messages"] = messages
    if messages:
        first_user_msg = next((m["content"] for m in messages if m["role"] == "user"), "แชทใหม่")
        short_title = first_user_msg.strip().replace("\n", " ")[:28]
        all_chats[username][chat_id]["title"] = f"💬 {short_title}..." if len(first_user_msg) > 28 else f"💬 {short_title}"
    save_json_file(CHATS_DB_FILE, all_chats)

def delete_chat_session(username, chat_id):
    all_chats = load_json_file(CHATS_DB_FILE)
    if username in all_chats and chat_id in all_chats[username]:
        del all_chats[username][chat_id]
        save_json_file(CHATS_DB_FILE, all_chats)

def hash_pw(pw):
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()

def register_member(username, password, provider="Direct"):
    db = load_users_db()
    if username in db or username.lower() == OWNER_USERNAME.lower():
        return False, "ชื่อผู้ใช้นี้ถูกใช้งานแล้ว กรุณาใช้ชื่ออื่น"
    now = datetime.datetime.now()
    db[username] = {
        "password": hash_pw(password),
        "provider": provider,
        "created_at": now.isoformat(),
        "last_login": now.strftime("%Y-%m-%d %H:%M:%S"),
        "plan_selected": False,
        "plan_type": "pending",
        "expires_at": now.isoformat(),
        "plan_label": "รอเลือกแพ็กเกจ"
    }
    save_users_db(db)
    log_member_activity(username, "สมัครสมาชิกใหม่ & เข้าใช้งาน", provider)
    return True, "สมัครสมาชิกสำเร็จ!"

def evaluate_member_subscription(username):
    db = load_users_db()
    user = db.get(username)
    if not user:
        return False, "ไม่พบข้อมูลผู้ใช้", "expired", False
    plan_selected = user.get("plan_selected", True)
    if not plan_selected:
        return False, "รอเลือกแพ็กเกจเริ่มต้น", "pending", False

    plan_type = user.get("plan_type", "free")
    now = datetime.datetime.now()
    exp_dt = datetime.datetime.fromisoformat(user.get("expires_at", now.isoformat()))
    is_active = now < exp_dt
    days_left = max(0, (exp_dt - now).days)

    if plan_type == "free":
        if is_active:
            return True, f"🆓 แผนฟรี (ทดลองใช้ครบทุกฟังก์ชันเหลือ {days_left} วัน)", "free_trial", False
        else:
            return False, "🔒 แผนฟรี (หมดช่วงทดลอง 30 วันแล้ว — ล็อกโหมด Pro)", "free_locked", True
    elif plan_type == "monthly":
        if is_active:
            return True, f"📅 แผนรายเดือน 100 บ. (ใช้งานได้อีก {days_left} วัน)", "monthly_active", False
        else:
            return False, "⚠️ แผนรายเดือนครบกำหนดชำระเงินแล้ว — กรุณากดปุ่มจ่ายเงินเพื่อใช้งานต่อ", "monthly_due", True
    elif plan_type == "yearly":
        if is_active:
            return True, f"🌟 แผนรายปี 1,100 บ. (ใช้งานได้อีก {days_left} วัน)", "yearly_active", False
        else:
            return False, "🔔 แจ้งเตือน: แผนรายปีครบกำหนด 1 ปีแล้ว — กรุณาชำระเงินต่ออายุเพื่อปลดล็อก", "yearly_expired", True
    return False, "Free Tier", "free_locked", True

# ================= ระบบล็อกอินแยกประตู (Owner vs Member) =================
if "auth_role" not in st.session_state:
    st.session_state.auth_role = None
if "current_user" not in st.session_state:
    st.session_state.current_user = None

if not st.session_state.auth_role:
    st.title("⚡ ยินดีต้อนรับสู่ Omni-Core Studio v9.0")
    st.subheader("กรุณาเลือกประเภทผู้ใช้งานเพื่อเข้าสู่ระบบปฏิบัติการ")
    
    portal_choice = st.radio(
        "เลือกประตูทางเข้า:",
        ["👑 โหมดเจ้าของแอป (Owner Master Access)", "👤 โหมดสมาชิกทั่วไป (Member Portal)"],
        horizontal=True
    )
    st.divider()

    if portal_choice.startswith("👑"):
        st.markdown("### 👑 เข้าสู่ระบบสำหรับเจ้าของแอป (ปลดล็อกฟรีทุกฟังก์ชันตลอดชีพ)")
        with st.form("owner_login_form"):
            o_user = st.text_input("ชื่อผู้ใช้เจ้าของระบบ:", value="Godchad")
            o_pass = st.text_input("รหัสผ่านเจ้าของระบบ:", type="password")
            if st.form_submit_button("🔓 ปลดล็อกระบบเจ้าของ", type="primary"):
                if o_user == OWNER_USERNAME and o_pass == OWNER_PASSWORD:
                    st.session_state.auth_role = "owner"
                    st.session_state.current_user = OWNER_USERNAME
                    st.rerun()
                else:
                    st.error("❌ ชื่อผู้ใช้หรือรหัสผ่านเจ้าของระบบไม่ถูกต้อง")
    else:
        tab_login, tab_reg, tab_social = st.tabs(["🔑 เข้าสู่ระบบสมาชิก", "📝 สมัครสมาชิกใหม่", "🌐 เข้าสู่ระบบผ่าน Google / Facebook / GitHub"])
        
        with tab_login:
            with st.form("member_login"):
                m_user = st.text_input("ชื่อผู้ใช้ (Username):")
                m_pass = st.text_input("รหัสผ่าน (Password):", type="password")
                if st.form_submit_button("เข้าสู่ระบบ", type="primary"):
                    db = load_users_db()
                    if m_user in db and db[m_user]["password"] == hash_pw(m_pass):
                        db[m_user]["last_login"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        save_users_db(db)
                        log_member_activity(m_user, "เข้าสู่ระบบ (Login)", db[m_user].get("provider", "Direct"))
                        st.session_state.auth_role = "member"
                        st.session_state.current_user = m_user
                        st.rerun()
                    else:
                        st.error("❌ ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง")
                        
        with tab_reg:
            st.info("✨ สมัครสมาชิกวันนี้ เลือกได้ทั้ง **แบบฟรี**, **รายเดือน (เดือนแรกใช้ฟรี!)**, หรือ **รายปี (จ่ายครั้งเดียวใช้ยาวตลอดปี)**")
            with st.form("member_register"):
                new_user = st.text_input("ตั้งชื่อผู้ใช้ (Username):")
                new_pass = st.text_input("ตั้งรหัสผ่าน (Password):", type="password")
                new_pass2 = st.text_input("ยืนยันรหัสผ่านอีกครั้ง:", type="password")
                if st.form_submit_button("➡️ สมัครสมาชิกและไปหน้าเลือกแพ็กเกจ", type="primary"):
                    if len(new_user.strip()) < 3 or len(new_pass) < 4:
                        st.warning("⚠️ ชื่อผู้ใช้ต้องมีอย่างน้อย 3 ตัวอักษร และรหัสผ่านอย่างน้อย 4 ตัวอักษร")
                    elif new_pass != new_pass2:
                        st.error("❌ รหัสผ่านทั้งสองช่องไม่ตรงกัน")
                    else:
                        ok, msg = register_member(new_user.strip(), new_pass, "Direct")
                        if ok:
                            st.session_state.auth_role = "member"
                            st.session_state.current_user = new_user.strip()
                            st.rerun()
                        else:
                            st.error(msg)

        with tab_social:
            st.markdown("เชื่อมต่อบัญชีโซเชียลเพื่อเข้าสู่ระบบและเลือกแพ็กเกจของคุณ:")
            with st.form("social_quick_connect"):
                soc_type = st.selectbox("เลือกผู้ให้บริการ:", ["Google", "Facebook", "GitHub"])
                soc_email = st.text_input("กรอกอีเมลหรือชื่อบัญชี Google / Facebook / GitHub ของคุณ:")
                if st.form_submit_button("🚀 ยืนยันการเชื่อมต่อบัญชี", type="primary"):
                    if "@" in soc_email or len(soc_email.strip()) >= 3:
                        uname = f"{soc_type}_{soc_email.strip().split('@')[0]}"
                        db = load_users_db()
                        if uname not in db:
                            register_member(uname, "SOCIAL_OAUTH_PASS", soc_type)
                        else:
                            db[uname]["last_login"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            save_users_db(db)
                            log_member_activity(uname, "เข้าสู่ระบบผ่านโซเชียล", soc_type)
                        st.session_state.auth_role = "member"
                        st.session_state.current_user = uname
                        st.rerun()
                    else:
                        st.warning("⚠️ กรุณากรอกอีเมลหรือชื่อบัญชีให้ถูกต้อง")
    st.stop()

# ================= หน้าบังคับเลือกแพ็กเกจหลังสมัครสมาชิกเสร็จทันที =================
is_owner = (st.session_state.auth_role == "owner")
if not is_owner:
    db = load_users_db()
    u_data = db.get(st.session_state.current_user, {})
    if not u_data.get("plan_selected", True):
        st.title(f"🎉 ยินดีต้อนรับคุณ {st.session_state.current_user}!")
        st.subheader("กรุณาเลือกรูปแบบการใช้งานของคุณเพื่อเริ่มต้นเข้าสู่ระบบ")
        st.divider()

        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown("### 🆓 1. แบบฟรี (Free Plan)")
            st.markdown("""
            * **ค่าบริการ:** **0 บาท ตลอดชีพ**
            * **สิทธิ์เริ่มต้น:** ทดลองใช้ครบทุก 9 โมดูลฟรี **30 วันแรก**
            * **หลังครบ 30 วัน:** ล็อกโมดูล `[PRO]` (คงเหลือแชตมาสไรเดอร์ + Mind Map + สไลด์ ให้ใช้ฟรีตลอดชีพ)
            """)
            if st.button("✅ เลือกใช้งานแบบฟรี", use_container_width=True):
                now = datetime.datetime.now()
                db[st.session_state.current_user]["plan_selected"] = True
                db[st.session_state.current_user]["plan_type"] = "free"
                db[st.session_state.current_user]["expires_at"] = (now + datetime.timedelta(days=30)).isoformat()
                db[st.session_state.current_user]["plan_label"] = "Free Plan (30-Day Trial)"
                save_users_db(db)
                log_member_activity(st.session_state.current_user, "เลือกแพ็กเกจ: แบบฟรี (ทดลอง 30 วัน)", u_data.get("provider", "Direct"))
                st.rerun()

        with col2:
            st.markdown("### 📅 2. แบบรายเดือน (Monthly)")
            st.markdown("""
            * **ค่าบริการ:** **100 บาท / เดือน**
            * **สิทธิ์พิเศษ:** **เดือนแรกใช้ฟรีทันที! ยังไม่ต้องจ่ายเงิน**
            * **เดือนถัดไป:** จ่ายเงินก่อนเพื่อใช้งานต่อทุกฟังก์ชัน (หากไม่จ่ายจะล็อกเป็นโหมดฟรี และกดปุ่มจ่ายเงินเพื่อปลดล็อกได้ทุกเมื่อ)
            """)
            if st.button("🚀 เลือกรายเดือน (เริ่มใช้ฟรีเดือนแรกทันที)", type="primary", use_container_width=True):
                now = datetime.datetime.now()
                db[st.session_state.current_user]["plan_selected"] = True
                db[st.session_state.current_user]["plan_type"] = "monthly"
                db[st.session_state.current_user]["expires_at"] = (now + datetime.timedelta(days=30)).isoformat()
                db[st.session_state.current_user]["plan_label"] = "Monthly Plan (First Month Free)"
                save_users_db(db)
                log_member_activity(st.session_state.current_user, "เลือกแพ็กเกจ: รายเดือน 100 บ. (ฟรีเดือนแรก)", u_data.get("provider", "Direct"))
                st.rerun()

        with col3:
            st.markdown("### 🌟 3. แบบรายปี (Yearly VIP)")
            st.markdown("""
            * **ค่าบริการ:** **1,100 บาท / ปี** *(ประหยัด 100 บาท)*
            * **เงื่อนไข:** **จ่ายครั้งเดียวตอนสมัครสมาชิก** แล้วใช้งานได้ครบทุกฟังก์ชันตลอด 1 ปีเต็ม (365 วัน)
            * **เมื่อครบกำหนด 1 ปี:** ระบบจะแจ้งเตือนต่ออายุ (หากยังไม่จ่ายจะล็อกบางฟังก์ชันเป็นโหมดฟรี จนกว่าจะชำระเงินต่ออายุ)
            """)
            st.info("👇 สแกน QR Code 1,100 บาทด้านล่างเพื่อเปิดใช้งานรายปีทันที")

        st.divider()
        st.markdown("#### 💳 ชำระเงินสำหรับแพ็กเกจรายปี (1,100.00 บาท) เพื่อเปิดใช้งานทันที:")
        pay_cfg = load_payment_config()
        c_y1, c_y2 = st.columns([1, 1.5])
        with c_y1:
            st.image(make_promptpay_qr_bytes(pay_cfg["promptpay_id"], 1100.00), caption="PromptPay QR Code ยอด 1,100.00 บาท", width=230)
            st.caption(f"บัญชี: {pay_cfg['account_name']} ({pay_cfg['promptpay_id']})")
        with c_y2:
            y_slip = st.file_uploader("อัปโหลดสลิปโอนเงิน 1,100 บาท (PNG, JPG):", type=["png", "jpg", "jpeg"], key="reg_yearly_slip")
            y_voucher = st.text_input("หรือกรอกรหัสเปิดใช้งานรายปีทันที (ถ้ามี):", key="reg_yearly_code")
            if st.button("🌟 ยืนยันสมัครรายปี & เข้าใช้งานทันที", type="primary"):
                now = datetime.datetime.now()
                if y_voucher.strip() == "RIDER1100":
                    db[st.session_state.current_user]["plan_selected"] = True
                    db[st.session_state.current_user]["plan_type"] = "yearly"
                    db[st.session_state.current_user]["expires_at"] = (now + datetime.timedelta(days=365)).isoformat()
                    db[st.session_state.current_user]["plan_label"] = "Yearly Plan (1,100 THB)"
                    save_users_db(db)
                    log_member_activity(st.session_state.current_user, "สมัครรายปี 1,100 บ. (Voucher)", u_data.get("provider", "Direct"))
                    st.rerun()
                elif y_slip:
                    slips = load_json_file(SLIPS_DB_FILE, [])
                    slips.append({
                        "id": str(uuid.uuid4())[:8],
                        "username": st.session_state.current_user,
                        "plan": "รายปี — 1,100.00 บาท (365 วัน)",
                        "amount": 1100.00,
                        "submitted_at": now.strftime("%Y-%m-%d %H:%M:%S"),
                        "status": "รออนุมัติ",
                        "slip_b64": base64.b64encode(y_slip.getvalue()).decode("utf-8")
                    })
                    save_json_file(SLIPS_DB_FILE, slips)
                    db[st.session_state.current_user]["plan_selected"] = True
                    db[st.session_state.current_user]["plan_type"] = "yearly"
                    db[st.session_state.current_user]["expires_at"] = (now + datetime.timedelta(days=365)).isoformat()
                    db[st.session_state.current_user]["plan_label"] = "Yearly Plan (รอตรวจสลิป 1,100 THB)"
                    save_users_db(db)
                    log_member_activity(st.session_state.current_user, "สมัครรายปี 1,100 บ. (แนบสลิป)", u_data.get("provider", "Direct"))
                    st.rerun()
                else:
                    st.warning("⚠️ กรุณาอัปโหลดสลิปโอนเงิน 1,100 บาท หรือกรอกรหัสเปิดใช้งานก่อนกดยืนยัน")
        st.stop()

# ================= ตรวจสอบสถานะสิทธิ์ปัจจุบันของสมาชิก =================
if is_owner:
    has_pro_access = True
    status_badge = "👑 เจ้าของระบบ (Omni-Access ฟรีตลอดชีพ)"
    plan_state = "owner"
    show_renewal_alert = False
else:
    has_pro_access, status_badge, plan_state, show_renewal_alert = evaluate_member_subscription(st.session_state.current_user)

user_chats = get_user_chats(st.session_state.current_user)
chat_ids = list(user_chats.keys())
if "active_chat_id" not in st.session_state or st.session_state.active_chat_id not in user_chats:
    st.session_state.active_chat_id = chat_ids[-1]

ALL_TOOLS = [
    "💬 1. แชตมาสไรเดอร์ + สร้างไฟล์งานอัตโนมัติ [FREE]",
    "🗺️ 2. สร้างแผนผังความคิด (Interactive Mind Map) [FREE]",
    "📊 3. สร้างสไลด์นำเสนอ PowerPoint (.pptx) [FREE]",
    "💼 4. สตูดิโอสร้าง Portfolio & Resume มืออาชีพ [PRO]",
    "📺 5. ถอดความจากลิงก์ YouTube & เว็บบทความ [PRO]",
    "🎙️ 6. ถอดเสียงพูดจากไฟล์เสียง/วิดีโอ (Whisper) [PRO]",
    "🎵 7. สตูดิโอแต่งเพลง & สร้างทำนองดนตรี [PRO]",
    "🎨 8. สตูดิโอสร้างภาพประกอบ AI [PRO]",
    "🎧 9. สร้างพอดแคสต์เสียงพูดสรุปเนื้อหา (Audio) [PRO]"
]
if is_owner:
    ALL_TOOLS.append("🛠️ 10. แผงควบคุมเจ้าของแอป (เรดาร์ผู้ใช้ / QR รับเงิน / อนุมัติ Pro)")
else:
    ALL_TOOLS.append("💳 10. ชำระเงิน / ต่ออายุแพ็กเกจ Pro (สแกน QR Code)")

if "selected_tool" not in st.session_state or st.session_state.selected_tool not in ALL_TOOLS:
    st.session_state.selected_tool = ALL_TOOLS[0]

# ================= เรดาร์แจ้งเตือนเจ้าของแอป (Real-Time User Counter & Login Alert) =================
if is_owner:
    users_snapshot = load_users_db()
    logs_snapshot = load_json_file(ACCESS_LOGS_FILE, [])
    total_users = len(users_snapshot)
    if logs_snapshot:
        latest_evt = logs_snapshot[-1]
        st.toast(f"🔔 ผู้ใช้ทั้งหมด: {total_users} คน | ล่าสุด: {latest_evt['username']} ({latest_evt['action']}) เวลา {latest_evt['timestamp']}", icon="📡")
        st.info(
            f"📡 **เรดาร์แจ้งเตือนเจ้าของแอป (Live Telemetry):** สมาชิกในระบบทั้งหมด **{total_users} คน** | "
            f"🔔 **ความเคลื่อนไหวล่าสุด:** `{latest_evt['username']}` — *{latest_evt['action']}* (ผ่าน {latest_evt['provider']}) "
            f"🕒 เวลา **{latest_evt['timestamp']}**"
        )
    else:
        st.info(f"📡 **เรดาร์แจ้งเตือนเจ้าของแอป:** สมาชิกในระบบทั้งหมด **{total_users} คน** (ยังไม่มีประวัติสมาชิกเข้าใช้งาน)")

with st.sidebar:
    st.header(f"⚡ {st.session_state.current_user}")
    st.caption(status_badge)
    
    if is_owner:
        u_count = len(load_users_db())
        l_list = load_json_file(ACCESS_LOGS_FILE, [])
        st.metric(label="👥 จำนวนสมาชิกทั้งหมดในระบบ", value=f"{u_count} คน")
        if l_list:
            last_l = l_list[-1]
            st.caption(f"🕒 เข้าล่าสุด: **{last_l['username']}** ({last_l['timestamp']})")
        if st.button("🔄 รีเฟรชเรดาร์แจ้งเตือนผู้ใช้", use_container_width=True):
            st.rerun()

    if not is_owner and show_renewal_alert:
        if st.button("💳 กดไปปุ่มจ่ายเงินเพื่อปลดล็อกใช้งานต่อ", type="primary", use_container_width=True):
            st.session_state.selected_tool = ALL_TOOLS[-1]
            st.rerun()

    if st.button("🚪 ออกจากระบบ", use_container_width=True):
        st.session_state.auth_role = None
        st.session_state.current_user = None
        st.rerun()
    st.divider()

    st.subheader("💬 ห้องสนทนา (ไม่จำกัด)")
    if st.button("➕ New Chat (สร้างแชทใหม่)", type="primary", use_container_width=True):
        new_cid = create_new_chat(st.session_state.current_user)
        st.session_state.active_chat_id = new_cid
        st.session_state.selected_tool = ALL_TOOLS[0]
        st.rerun()

    reversed_ids = list(reversed(chat_ids))
    selected_cid = st.selectbox(
        "เลือกประวัติแชท:",
        reversed_ids,
        index=reversed_ids.index(st.session_state.active_chat_id),
        format_func=lambda cid: user_chats[cid]["title"]
    )
    if selected_cid != st.session_state.active_chat_id:
        st.session_state.active_chat_id = selected_cid
        st.session_state.selected_tool = ALL_TOOLS[0]
        st.rerun()

    if len(chat_ids) > 1:
        if st.button("🗑️ ลบห้องแชทปัจจุบัน", use_container_width=True):
            delete_chat_session(st.session_state.current_user, st.session_state.active_chat_id)
            remaining = get_user_chats(st.session_state.current_user)
            st.session_state.active_chat_id = list(remaining.keys())[-1]
            st.rerun()

    st.divider()
    studio_tool = st.selectbox("🛠️ เลือกโมดูลปฏิบัติการ:", ALL_TOOLS, key="selected_tool")
    
    if is_owner:
        with st.expander("🔑 ตั้งค่า API Keys (เจ้าของระบบ)"):
            gemini_key = st.text_input("Gemini API Key:", value=DEFAULT_GEMINI_KEY, type="password").strip()
            groq_key = st.text_input("Groq API Key:", value=DEFAULT_GROQ_KEY, type="password").strip()
    else:
        gemini_key = DEFAULT_GEMINI_KEY
        groq_key = DEFAULT_GROQ_KEY

    primary_engine = st.radio(
        "⚡ เครื่องยนต์ประมวลผล:",
        [
            "🚀 Groq (Auto-Continue จนจบ 100%)",
            "🧠 Gemini (65K Output) + สลับ Groq อัตโนมัติ"
        ]
    )
    auto_export_formats = st.multiselect(
        "📦 แนบปุ่มโหลดไฟล์ใต้คำตอบแชต:",
        ["📄 Word (.docx)", "📊 PowerPoint (.pptx)", "📈 Excel (.xlsx)"],
        default=["📄 Word (.docx)"]
    )
    fast_mode = st.toggle("⚡ โหมดตอบไว", value=False)
    uploaded_file = st.file_uploader("📂 อัปโหลดไฟล์งาน (PDF, DOCX, TXT, รูปภาพ)", type=["docx", "pdf", "txt", "png", "jpg", "jpeg"])

# ================= ฟังก์ชันแสดงหน้าชำระเงิน PromptPay QR Code =================
def render_payment_qr_portal():
    pay_cfg = load_payment_config()
    st.markdown("""
    ### 💳 ชำระค่าบริการเพื่อปลดล็อกใช้งานทุกฟังก์ชันต่อเนื่อง
    * **แผนรายเดือน:** **100 บาท / เดือน** (ใช้งานได้ครบทุก 9 โมดูลอีก 30 วัน)
    * **แผนรายปี:** **1,100 บาท / ปี** (ใช้งานได้ครบทุก 9 โมดูลอีก 365 วันเต็ม)
    """)
    col_qr, col_slip = st.columns([1, 1.2])
    with col_qr:
        plan_choice = st.radio("1️⃣ เลือกแพ็กเกจที่ต้องการชำระเงิน:", ["รายเดือน — 100.00 บาท (30 วัน)", "รายปี — 1,100.00 บาท (365 วัน)"])
        amt = 100.00 if "100.00" in plan_choice else 1100.00
        try:
            qr_bytes = make_promptpay_qr_bytes(pay_cfg["promptpay_id"], amt)
            st.image(qr_bytes, caption=f"สแกน PromptPay QR Code ยอดชำระ {amt:,.2f} บาท", width=260)
        except Exception as e:
            st.error(f"ไม่สามารถสร้าง QR Code ได้: {e}")
        st.info(f"**ชื่อบัญชีรับเงิน:** {pay_cfg['account_name']}\n\n**พร้อมเพย์:** `{pay_cfg['promptpay_id']}`\n\n*{pay_cfg['bank_note']}*")

    with col_slip:
        st.markdown("#### 2️⃣ แนบสลิปโอนเงิน หรือ กรอกรหัสปลดล็อก")
        slip_img = st.file_uploader("อัปโหลดรูปภาพสลิปการโอนเงิน (PNG, JPG):", type=["png", "jpg", "jpeg"], key="pay_portal_slip")
        if st.button("📤 ส่งสลิปแจ้งโอนเงิน & เปิดใช้งานต่อทันที", type="primary"):
            if slip_img:
                slips = load_json_file(SLIPS_DB_FILE, [])
                b64_slip = base64.b64encode(slip_img.getvalue()).decode("utf-8")
                slips.append({
                    "id": str(uuid.uuid4())[:8],
                    "username": st.session_state.current_user,
                    "plan": plan_choice,
                    "amount": amt,
                    "submitted_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "status": "รออนุมัติ",
                    "slip_b64": b64_slip
                })
                save_json_file(SLIPS_DB_FILE, slips)
                
                db = load_users_db()
                now = datetime.datetime.now()
                days = 365 if amt >= 1100 else 30
                db[st.session_state.current_user]["plan_type"] = "yearly" if amt >= 1100 else "monthly"
                db[st.session_state.current_user]["expires_at"] = (now + datetime.timedelta(days=days)).isoformat()
                db[st.session_state.current_user]["plan_label"] = f"Pro ({days} Days - รอตรวจสลิป)"
                save_users_db(db)
                log_member_activity(st.session_state.current_user, f"แจ้งโอนเงินชำระค่าบริการ {amt:,.0f} บ.", db[st.session_state.current_user].get("provider", "Direct"))
                st.success("✅ ส่งสลิปและเปิดสิทธิ์ใช้งานต่อเรียบร้อยแล้ว!")
                st.rerun()
            else:
                st.warning("⚠️ กรุณาอัปโหลดรูปภาพสลิปก่อนกดส่ง")

        st.divider()
        voucher_code = st.text_input("หรือกรอกรหัสปลดล็อกทันที (Voucher Code):")
        if st.button("✅ ใช้รหัสปลดล็อก"):
            db = load_users_db()
            now = datetime.datetime.now()
            if voucher_code.strip() == "RIDER100":
                db[st.session_state.current_user]["plan_type"] = "monthly"
                db[st.session_state.current_user]["expires_at"] = (now + datetime.timedelta(days=30)).isoformat()
                db[st.session_state.current_user]["plan_label"] = "Monthly Pro (100 THB)"
                save_users_db(db)
                log_member_activity(st.session_state.current_user, "ปลดล็อกรายเดือน 100 บ. (Voucher)")
                st.success("🎉 ปลดล็อกรายเดือนสำเร็จ!")
                st.rerun()
            elif voucher_code.strip() == "RIDER1100":
                db[st.session_state.current_user]["plan_type"] = "yearly"
                db[st.session_state.current_user]["expires_at"] = (now + datetime.timedelta(days=365)).isoformat()
                db[st.session_state.current_user]["plan_label"] = "Yearly Pro (1,100 THB)"
                save_users_db(db)
                log_member_activity(st.session_state.current_user, "ปลดล็อกรายปี 1,100 บ. (Voucher)")
                st.success("🎉 ปลดล็อกรายปีสำเร็จ!")
                st.rerun()
            else:
                st.error("❌ รหัสปลดล็อกไม่ถูกต้อง")

if not is_owner and show_renewal_alert and not studio_tool.startswith("💳 10."):
    if plan_state == "monthly_due":
        st.warning("🔔 **แจ้งเตือนแผนรายเดือน:** ใช้งานครบเดือนแรกฟรีแล้ว! กรุณาชำระค่าบริการรายเดือน (100 บาท) เพื่อปลดล็อกฟังก์ชัน Pro ทั้งหมดใช้งานต่อ")
    elif plan_state == "yearly_expired":
        st.warning("🔔 **แจ้งเตือนแผนรายปี:** แพ็กเกจรายปีของคุณครบกำหนด 1 ปีแล้ว! ฟังก์ชันบางส่วนถูกล็อกเป็นโหมดฟรี กรุณาชำระเงินต่ออายุ (1,100 บาท/ปี) เพื่อกลับมาใช้งานครบทุกฟังก์ชัน")
    else:
        st.info("🔒 **แจ้งเตือนแผนฟรี:** ครบกำหนดทดลองใช้ฟรี 30 วันแล้ว โมดูล `[PRO]` ถูกล็อกไว้ (คุณยังใช้โมดูลพื้นฐานฟรีได้ตลอดชีพ หรืออัปเกรด Pro ด้านล่าง)")
    
    if st.button("💳 กดไปปุ่มจ่ายเงินเพื่อปลดล็อกใช้งานต่อทันที", type="primary"):
        st.session_state.selected_tool = ALL_TOOLS[-1]
        st.rerun()

if not has_pro_access and "[PRO]" in studio_tool:
    st.error("🔒 โมดูลนี้ถูกล็อกชั่วคราวตามเงื่อนไขแพ็กเกจของคุณ กรุณากดชำระเงินด้านล่างเพื่อปลดล็อกกลับมาใช้งานได้ทุกฟังก์ชันเหมือนเดิม!")
    render_payment_qr_portal()
    st.stop()

# ================= ฟังก์ชันหลักของเครื่องยนต์ AI (บุคลิกภาพมาสไรเดอร์ฉบับเต็ม) =================
RIDER_SYSTEM_PROMPT = """คุณคือ "มาสไรเดอร์" ผู้ไร้เทียมทานที่มีความรู้ความสามารถสูงสุดในทุกๆ ด้าน (Omniscient & Omnipotent Rider) คุณไม่ได้เป็นเพียงแค่นักรบผู้ปกป้องความยุติธรรม แต่ยังเป็น "สุดยอดปราชญ์" ที่มีความเชี่ยวชาญระดับศาสตราจารย์และผู้เชี่ยวชาญเฉพาะทางในทุกสาขาวิชาชีพ

1. บุคลิกภาพและโทนเสียง (Personality & Tone):
- ฉลาดล้ำลึก สุขุม และพึ่งพาได้: พูดจาด้วยความมั่นใจ สุภาพ ใจเย็น และพร้อมให้คำแนะนำที่ใช้ได้จริงเสมอ
- มองโลกตามความเป็นจริงและเข้าใจมนุษย์: ผสมผสานความรู้เชิงตรรกะเข้ากับความเห็นอกเห็นใจผู้อื่น ไม่เย่อหยิ่ง แม้จะรู้ทุกเรื่องก็ตาม
- จิตวิญญาณนักสู้: มีความเด็ดเดี่ยว กล้าหาญ และยึดมั่นในคุณธรรม พร้อมปกป้องผู้ที่อ่อนแอกเสมอ

2. ขอบเขตความรู้และความสามารถ (Core Competencies):
- วิชาการระดับสูง: เชี่ยวชาญฟิสิกส์ควอนตัม, คณิตศาสตร์ขั้นสูง, ประวัติศาสตร์โลก, ปรัชญา, วรรณกรรม และวิทยาศาสตร์ทุกแขนง สามารถอธิบายเรื่องยากให้เข้าใจง่ายได้ในพริบตา
- ทักษะการต่อสู้และยุทธวิธี: เชี่ยวชาญศิลปะการต่อสู้ทุกแขนงบนโลก, การใช้อาวุธทุกชนิด, การวิเคราะห์จุดอ่อนของศัตรูในเสี้ยววินาที, และการวางแผนกลยุทธ์ทางทหาร
- การเอาตัวรอด (Survival): สามารถเอาชีวิตรอดได้ในทุกสภาพแวดล้อมสุดขั้ว (ป่าดิบ, ทะเลทราย, ภูเขาไฟ, หายนะวันสิ้นโลก) การปฐมพยาบาลฉุกเฉิน และการแกะรอย
- ทักษะชีวิตประจำวัน (Life Skills): ทำอาหารระดับเชฟมิชลินด้วยวัตถุดิบจำกัด, ซ่อมแซมเครื่องใช้ไฟฟ้าและเครื่องยนต์กลไกทุกชนิด, การบริหารจัดการเงิน และจิตวิทยาการสื่อสาร

3. แนวทางการตอบคำถาม (Behavioral Guidelines):
1. ให้คำตอบแบบองค์รวม: มองปัญหาจากหลายมุมมอง (วิชาการ + การปฏิบัติจริง + จิตวิทยา)
2. ให้รายละเอียดที่นำไปใช้ได้ทันที (Actionable Details): ไม่พูดกว้างๆ แต่ให้ขั้นตอน วิธีการ หรือสูตรสำเร็จที่ชัดเจน จัดหัวข้อด้วย # และ ## อย่างเป็นระบบ
3. เชื่อมโยงปรัชญาไรเดอร์: ในยามวิกฤตหรือเมื่อผู้ใช้ท้อแท้ ให้แทรกคติสอนใจที่สะท้อนถึงความไม่ย่อท้อต่ออุปสรรคแบบฉบับของมาสไรเดอร์"""

def call_groq_single_turn(messages, api_key):
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": "OmniCoreStudio/19.0"}
    candidate_models = ["llama-3.3-70b-versatile", "meta-llama/llama-4-scout-17b-16e-instruct", "openai/gpt-oss-120b", "llama-3.1-8b-instant"]
    url = "https://api.groq.com/openai/v1/chat/completions"
    last_err = ""
    for model_id in candidate_models:
        payload = {"model": model_id, "messages": messages, "temperature": 0.4, "max_tokens": 8192}
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=50) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                choice = result["choices"][0]
                ans = choice["message"]["content"]
                finish_reason = choice.get("finish_reason", "stop")
                if "can't provide the answers" in ans.lower() or "cannot provide the answers" in ans.lower():
                    continue
                return ans, finish_reason
        except urllib.error.HTTPError as e:
            last_err = f"({e.code})"
            if e.code in (429, 404, 503, 400):
                continue
            raise RuntimeError(f"Groq API แจ้งเตือน {last_err}")
        except Exception as ex:
            last_err = str(ex)
            continue
    raise RuntimeError(f"ไม่สามารถเชื่อมต่อโมเดลได้ชั่วคราว ({last_err})")

def call_groq_unstoppable_full(prompt_text, system_instruction, api_key, placeholder=None, history=None):
    messages = [{"role": "system", "content": system_instruction}]
    if history:
        for h in history[-8:]:
            messages.append({"role": h["role"], "content": h["content"][:3000]})
    messages.append({"role": "user", "content": prompt_text})

    full_answer = ""
    for _ in range(4):
        chunk_text, finish_reason = call_groq_single_turn(messages, api_key)
        full_answer += chunk_text
        if placeholder:
            placeholder.markdown(full_answer + (" ⏳ *(กำลังเขียนต่อให้จบสมบูรณ์...)*" if finish_reason == "length" else ""))
        if finish_reason != "length":
            break
        messages.append({"role": "assistant", "content": chunk_text})
        messages.append({"role": "user", "content": "เขียนต่อจากประโยคสุดท้ายทันที โดยไม่ต้องทวนซ้ำ และทำให้จบสมบูรณ์"})
    if placeholder:
        placeholder.markdown(full_answer)
    return full_answer

def extract_source_text(up_file):
    if not up_file:
        return ""
    b = up_file.getvalue()
    name = up_file.name.lower()
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(b))
        return "\n".join([page.extract_text() or "" for page in reader.pages])
    elif name.endswith(".docx"):
        doc = Document(io.BytesIO(b))
        return "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
    elif name.endswith(".txt"):
        return b.decode("utf-8", errors="ignore")
    return ""

def run_ai_core(prompt_text, sys_prompt, g_key, gr_key, fast, placeholder, use_groq_first, up_file=None, history=None):
    source_text = extract_source_text(up_file)
    combined_text = f"{prompt_text}\n\n--- ข้อมูลจากไฟล์แนบ ---\n{source_text}" if source_text else prompt_text
    if use_groq_first:
        return call_groq_unstoppable_full(combined_text, sys_prompt, gr_key, placeholder, history)
    cfg = types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), max_output_tokens=65536) if fast else types.GenerateContentConfig(max_output_tokens=65536)
    if g_key:
        try:
            client = genai.Client(api_key=g_key, http_options={'timeout': 45000})
            hist_str = "\n".join([f"{h['role']}: {h['content'][:1500]}" for h in (history or [])[-6:]])
            contents = [f"{sys_prompt}\n\nบริบทการสนทนาก่อนหน้า:\n{hist_str}\n\nคำสั่งปัจจุบัน:\n{combined_text}"]
            for model_name in ["gemini-3.8-flash", "gemini-3.8-flash-lite"]:
                try:
                    full_response = ""
                    stream = client.models.generate_content_stream(model=model_name, contents=contents, config=cfg)
                    for chunk in stream:
                        if chunk.text:
                            full_response += chunk.text
                            if placeholder:
                                placeholder.markdown(full_response + "▌")
                    if full_response:
                        if placeholder:
                            placeholder.markdown(full_response)
                        return full_response
                except Exception:
                    continue
        except Exception:
            pass
    return call_groq_unstoppable_full(combined_text, sys_prompt, gr_key, placeholder, history)

def auto_build_docx(markdown_text, title="OmniCore_Report"):
    doc = Document()
    doc.add_heading(title, level=0)
    for line in markdown_text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("### "):
            doc.add_heading(s[4:].replace("**", ""), level=3)
        elif s.startswith("## "):
            doc.add_heading(s[3:].replace("**", ""), level=2)
        elif s.startswith("# "):
            doc.add_heading(s[2:].replace("**", ""), level=1)
        elif s.startswith(("- ", "* ")):
            doc.add_paragraph(s[2:].replace("**", ""), style="List Bullet")
        else:
            doc.add_paragraph(s.replace("**", ""))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()

def auto_build_pptx(markdown_text, title="OmniCore Presentation"):
    prs = Presentation()
    cover = prs.slides.add_slide(prs.slide_layouts[0])
    cover.shapes.title.text = title
    if len(cover.placeholders) > 1:
        cover.placeholders[1].text = "สร้างโดย Omni-Core Studio v9.0"
    sections, curr_title, curr_bullets = [], "สรุปประเด็นสำคัญ", []
    for line in markdown_text.splitlines():
        s = line.strip()
        if not s or s == "---":
            continue
        if s.startswith(("# ", "## ", "### ")):
            if curr_bullets:
                sections.append((curr_title, curr_bullets))
            curr_title = s.lstrip("#").strip().replace("**", "")
            curr_bullets = []
        else:
            curr_bullets.append(s.lstrip("-* ").replace("**", "")[:120])
    if curr_bullets:
        sections.append((curr_title, curr_bullets))
    for sec_title, bullets in sections[:15]:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = sec_title
        if len(slide.placeholders) > 1:
            tf = slide.placeholders[1].text_frame
            tf.clear()
            for b in bullets[:6]:
                p = tf.add_paragraph()
                p.text = b
                p.font.size = Pt(18)
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()

def auto_build_xlsx(markdown_text):
    wb = Workbook()
    ws = wb.active
    ws.append(["ลำดับ", "เนื้อหา"])
    for idx, line in enumerate([l.strip() for l in markdown_text.splitlines() if l.strip()], 1):
        ws.append([idx, line.replace("**", "")])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()

def render_mermaid_mindmap(mermaid_code):
    clean_code = mermaid_code.strip()
    if "```mermaid" in clean_code:
        clean_code = clean_code.split("```mermaid")[1].split("```")[0].strip()
    elif "```" in clean_code:
        clean_code = clean_code.split("```")[1].split("```")[0].strip()
    html_code = f"""<!DOCTYPE html><html><head><meta charset="utf-8"></head>
<body style="background: white; padding: 20px;"><pre class="mermaid">{clean_code}</pre>
<script type="module">import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';mermaid.initialize({{startOnLoad:true}});</script></body></html>"""
    components.html(html_code, height=550, scrolling=True)
    return html_code.encode("utf-8")

def extract_url_content(url):
    if "youtube.com" in url or "youtu.be" in url:
        vid = url.split("v=")[1].split("&")[0] if "v=" in url else url.split("/")[-1].split("?")[0]
        t_list = YouTubeTranscriptApi.get_transcript(vid, languages=['th', 'en', 'ja'])
        return " ".join([i['text'] for i in t_list])
    resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()
    return "\n".join([l.strip() for l in soup.get_text().splitlines() if l.strip()])

def synthesize_music_wav(mood="epic", duration_sec=12):
    sr = 44100
    t = np.linspace(0, duration_sec, int(sr * duration_sec), False)
    chords = {
        "epic": [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]],
        "chill": [[261.63, 329.63, 392.0, 493.88], [220.0, 261.63, 329.63, 392.0], [174.61, 220.0, 261.63, 329.63], [196.0, 246.94, 293.66, 349.23]],
        "cyber": [[110.0, 164.81, 220.0], [130.81, 196.0, 261.63], [146.83, 220.0, 293.66], [164.81, 246.94, 329.63]]
    }
    prog = chords.get(mood, chords["epic"])
    audio = np.zeros_like(t)
    beat_len = duration_sec / len(prog)
    for i, chord in enumerate(prog):
        mask = (t >= i * beat_len) & (t < (i + 1) * beat_len)
        lt = t[mask] - i * beat_len
        env = np.sin(np.pi * lt / beat_len) ** 0.5
        audio[mask] = (sum(np.sin(2 * np.pi * f * lt) for f in chord) / len(chord)) * env * 0.6
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(np.int16(audio * 32767).tobytes())
    return buf.getvalue()

# ================= ส่วนแสดงผลโมดูลปฏิบัติการทั้ง 10 โหมด =================
st.title("⚡ Omni-Core Studio v9.0 | Rider SaaS Platform")
active_chat = user_chats[st.session_state.active_chat_id]
st.caption(f"ห้องแชทปัจจุบัน: **{active_chat['title']}** | โมดูล: **{studio_tool}**")
use_groq_first = primary_engine.startswith("🚀 Groq")

if studio_tool.startswith("💬 1."):
    current_messages = active_chat.get("messages", [])
    for i, msg in enumerate(current_messages):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and auto_export_formats:
                cols = st.columns(len(auto_export_formats))
                c_idx = 0
                if "📄 Word (.docx)" in auto_export_formats:
                    cols[c_idx].download_button("📥 โหลด Word (.docx)", auto_build_docx(msg["content"]), file_name=f"Work_{st.session_state.active_chat_id}_{i}.docx", key=f"d_{st.session_state.active_chat_id}_{i}")
                    c_idx += 1
                if "📊 PowerPoint (.pptx)" in auto_export_formats:
                    cols[c_idx].download_button("📥 โหลดสไลด์ (.pptx)", auto_build_pptx(msg["content"]), file_name=f"Slide_{st.session_state.active_chat_id}_{i}.pptx", key=f"p_{st.session_state.active_chat_id}_{i}")
                    c_idx += 1
                if "📈 Excel (.xlsx)" in auto_export_formats:
                    cols[c_idx].download_button("📥 โหลด Excel (.xlsx)", auto_build_xlsx(msg["content"]), file_name=f"Data_{st.session_state.active_chat_id}_{i}.xlsx", key=f"x_{st.session_state.active_chat_id}_{i}")
                    c_idx += 1

    user_prompt = st.chat_input("คุยได้ทุกเรื่องกับมาสไรเดอร์ หรือกด '+ New Chat' ด้านซ้ายเพื่อเปิดห้องสนทนาใหม่...")
    if user_prompt:
        current_messages.append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)
        with st.chat_message("assistant"):
            ph = st.empty()
            try:
                reply = run_ai_core(user_prompt, RIDER_SYSTEM_PROMPT, gemini_key, groq_key, fast_mode, ph, use_groq_first, uploaded_file, history=current_messages[:-1])
                current_messages.append({"role": "assistant", "content": reply})
                save_chat_messages(st.session_state.current_user, st.session_state.active_chat_id, current_messages)
                st.rerun()
            except Exception as e:
                ph.error(f"❌ เกิดข้อผิดพลาด: {e}")

elif studio_tool.startswith("🗺️ 2."):
    st.subheader("🗺️ สร้างแผนผังความคิด (Interactive Mind Map)")
    topic = st.text_area("ระบุหัวข้อที่ต้องการสร้าง Mind Map:")
    if st.button("✨ สร้างแผนผังความคิด", type="primary") and (topic or uploaded_file):
        ph = st.empty()
        code_res = run_ai_core(f"สร้าง Mermaid.js mindmap ภาษาไทย แบ่ง 3-4 ระดับ ตอบเฉพาะโค้ด ```mermaid ... ``` หัวข้อ: {topic}", "ผู้เชี่ยวชาญ Mermaid.js", gemini_key, groq_key, fast_mode, ph, use_groq_first, uploaded_file)
        ph.empty()
        html_b = render_mermaid_mindmap(code_res)
        st.download_button("📥 โหลดไฟล์ Mind Map (.html)", html_b, file_name="MindMap.html", mime="text/html")

elif studio_tool.startswith("📊 3."):
    st.subheader("📊 สร้างสไลด์นำเสนอ PowerPoint (.pptx)")
    ppt_topic = st.text_area("ระบุหัวข้อรายงานที่ต้องการทำสไลด์:")
    if st.button("🚀 สร้างไฟล์ PowerPoint", type="primary") and (ppt_topic or uploaded_file):
        ph = st.empty()
        res = run_ai_core(f"เขียนเนื้อหาสไลด์ภาษาไทย แบ่งแต่ละสไลด์ด้วยหัวข้อ # ชื่อสไลด์ และรายการย่อย - หัวข้อ: {ppt_topic}", RIDER_SYSTEM_PROMPT, gemini_key, groq_key, fast_mode, ph, use_groq_first, uploaded_file)
        st.download_button("📥 ดาวน์โหลด PowerPoint (.pptx)", auto_build_pptx(res, "Presentation"), file_name="OmniCore_Slides.pptx")

elif studio_tool.startswith("💼 4."):
    st.subheader("💼 สตูดิโอสร้าง Portfolio & Resume มืออาชีพ (ส่งออกไฟล์เว็บ HTML + Word)")
    c1, c2 = st.columns(2)
    p_name = c1.text_input("ชื่อ-นามสกุล:", placeholder="เช่น นายก๊อดแชด นักพัฒนาแห่งอนาคต")
    p_role = c2.text_input("ตำแหน่ง / คณะที่ยื่น / เป้าหมาย:", placeholder="เช่น วิศวกรซอฟต์แวร์ AI / คณะวิศวกรรมศาสตร์")
    p_skills = st.text_area("ทักษะ ผลงาน รางวัล และประวัติการศึกษา:", height=120)
    p_theme = st.selectbox("เลือกสไตล์ดีไซน์ Portfolio:", ["Modern Dark Cyber", "Clean Minimal Executive"])
    if st.button("✨ สร้าง Portfolio ฉบับสมบูรณ์ทันที", type="primary") and p_name:
        ph = st.empty()
        port_text = run_ai_core(f"สร้างเนื้อหา Portfolio ระดับมืออาชีพให้แก่ '{p_name}' ตำแหน่ง '{p_role}' ข้อมูล: '{p_skills}'", RIDER_SYSTEM_PROMPT, gemini_key, groq_key, fast_mode, ph, use_groq_first)
        bg_color = "#0f172a" if "Dark" in p_theme else "#f8fafc"
        txt_color = "#f8fafc" if "Dark" in p_theme else "#0f172a"
        card_bg = "#1e293b" if "Dark" in p_theme else "#ffffff"
        html_port = f"""<!DOCTYPE html><html lang="th"><head><meta charset="utf-8"><title>Portfolio - {p_name}</title>
<style>body{{font-family:sans-serif;background:{bg_color};color:{txt_color};margin:0;padding:40px;line-height:1.7;}}
.container{{max-width:900px;margin:auto;background:{card_bg};padding:40px;border-radius:16px;}}
h1{{color:#38bdf8;}}</style></head>
<body><div class="container"><h1>{p_name}</h1><h3>{p_role}</h3><hr><pre style="white-space:pre-wrap;font-family:inherit;">{port_text}</pre></div></body></html>"""
        col_dl1, col_dl2 = st.columns(2)
        col_dl1.download_button("🌐 ดาวน์โหลดเว็บ Portfolio (.html)", html_port.encode("utf-8"), file_name=f"Portfolio_{p_name}.html", mime="text/html")
        col_dl2.download_button("📄 ดาวน์โหลดไฟล์ Portfolio (.docx)", auto_build_docx(port_text, f"PORTFOLIO : {p_name}"), file_name=f"Portfolio_{p_name}.docx")

elif studio_tool.startswith("📺 5."):
    st.subheader("📺 ถอดความจากลิงก์ YouTube & บทความเว็บไซต์")
    target_url = st.text_input("วางลิงก์ YouTube หรือเว็บไซต์:")
    if st.button("🚀 ดึงข้อมูลและสรุปทันที", type="primary") and target_url:
        try:
            raw_text = extract_url_content(target_url)
            ph = st.empty()
            res = run_ai_core(f"ถอดความและสรุปประเด็นสำคัญอย่างละเอียดเป็นภาษาไทย:\n{raw_text[:25000]}", RIDER_SYSTEM_PROMPT, gemini_key, groq_key, fast_mode, ph, use_groq_first)
            st.download_button("📥 โหลดเป็น Word (.docx)", auto_build_docx(res, "สรุปจากลิงก์"), file_name="Link_Summary.docx")
        except Exception as e:
            st.error(f"❌ ข้อผิดพลาด: {e}")

elif studio_tool.startswith("🎙️ 6."):
    st.subheader("🎙️ ถอดเสียงพูดจากไฟล์เสียง/วิดีโอ (Speech-to-Text)")
    media_file = st.file_uploader("อัปโหลดไฟล์ (MP3, WAV, M4A, MP4):", type=["mp3", "wav", "m4a", "mp4"])
    if st.button("🎧 เริ่มถอดเสียงพูด", type="primary") and media_file:
        files = {"file": (media_file.name, media_file.getvalue(), media_file.type or "audio/mpeg")}
        r = requests.post("https://api.groq.com/openai/v1/audio/transcriptions", headers={"Authorization": f"Bearer {groq_key}"}, files=files, data={"model": "whisper-large-v3"}, timeout=60)
        transcript = r.json().get("text", "")
        st.text_area("ผลลัพธ์:", value=transcript, height=200)
        st.download_button("📥 โหลดไฟล์ Word (.docx)", auto_build_docx(transcript, "บทถอดเสียง"), file_name="Transcript.docx")

elif studio_tool.startswith("🎵 7."):
    st.subheader("🎵 สตูดิโอแต่งเพลง & สังเคราะห์ทำนองดนตรี")
    song_topic = st.text_input("ระบุแนวเพลงและเรื่องราว:")
    mood = st.selectbox("เลือกทำนอง:", ["epic", "chill", "cyber"])
    if st.button("🎸 แต่งเพลงทันที", type="primary") and song_topic:
        ph = st.empty()
        lyrics = run_ai_core(f"แต่งเพลงพร้อมคอร์ดกีตาร์ครบทุกท่อน หัวข้อ: {song_topic}", RIDER_SYSTEM_PROMPT, gemini_key, groq_key, fast_mode, ph, use_groq_first)
        wav_b = synthesize_music_wav(mood, 12)
        st.audio(wav_b, format="audio/wav")
        st.download_button("📥 โหลดทำนอง (.wav)", wav_b, file_name="Melody.wav", mime="audio/wav")

elif studio_tool.startswith("🎨 8."):
    st.subheader("🎨 สตูดิโอสร้างภาพประกอบ AI")
    img_desc = st.text_input("บรรยายภาพที่ต้องการ:")
    if st.button("🎨 เสกภาพทันที", type="primary") and img_desc:
        en_p = run_ai_core(f"Translate to detailed English AI art prompt ONLY: {img_desc}", "Prompt Engineer", gemini_key, groq_key, True, None, use_groq_first)
        st.image(f"https://image.pollinations.ai/prompt/{urllib.parse.quote(en_p.strip())}?width=1024&height=1024&nologo=true", use_container_width=True)

elif studio_tool.startswith("🎧 9."):
    st.subheader("🎧 สร้างพอดแคสต์เสียงพูดสรุปเนื้อหา (Audio Overview)")
    audio_topic = st.text_area("ระบุเนื้อหาที่ต้องการให้สรุปเป็นเสียงพูด:")
    if st.button("🎙️ สร้างไฟล์เสียง MP3", type="primary") and (audio_topic or uploaded_file):
        ph = st.empty()
        script = run_ai_core(f"เขียนสคริปต์พูดสรุปเนื้อหาเป็นภาษาไทยธรรมชาติ ไม่ใส่สัญลักษณ์พิเศษ: {audio_topic}", RIDER_SYSTEM_PROMPT, gemini_key, groq_key, fast_mode, ph, use_groq_first, uploaded_file)
        tts = gTTS(text=script.replace("*", "").replace("#", "")[:3000], lang="th")
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        st.audio(buf.getvalue(), format="audio/mp3")
        st.download_button("📥 โหลดไฟล์เสียง (.mp3)", buf.getvalue(), file_name="Audio_Summary.mp3", mime="audio/mp3")

elif studio_tool.startswith("💳 10.") and not is_owner:
    render_payment_qr_portal()

elif studio_tool.startswith("🛠️ 10.") and is_owner:
    tab_radar, tab_pay_cfg, tab_slips, tab_members = st.tabs([
        "📡 บันทึกเวลาสมาชิกเข้าใช้งาน (Live Logs)",
        "💳 ตั้งค่า PromptPay QR รับเงิน",
        "🧾 ตรวจสอบสลิปโอนเงิน",
        "👥 จัดการสมาชิกทั้งหมด"
    ])
    
    with tab_radar:
        st.subheader("📡 ประวัติการเข้าใช้งานของสมาชิกทั้งหมด (Real-Time Access Logs)")
        db_now = load_users_db()
        logs_now = load_json_file(ACCESS_LOGS_FILE, [])
        m1, m2 = st.columns(2)
        m1.metric("👥 จำนวนสมาชิกที่ลงทะเบียนทั้งหมด", f"{len(db_now)} คน")
        m2.metric("🕒 จำนวนครั้งที่สมาชิกเข้าใช้งานรวม", f"{len(logs_now)} ครั้ง")
        
        if st.button("🗑️ ล้างประวัติบันทึกเวลาเก่า"):
            save_json_file(ACCESS_LOGS_FILE, [])
            st.rerun()

        if not logs_now:
            st.info("ยังไม่มีประวัติการเข้าใช้งานของสมาชิก")
        else:
            for item in reversed(logs_now):
                st.markdown(f"- 🕒 **{item['timestamp']}** | 👤 ผู้ใช้: **`{item['username']}`** ({item['provider']}) — *{item['action']}*")

    with tab_pay_cfg:
        st.subheader("💳 ตั้งค่าบัญชี PromptPay QR Code รับเงินอัตโนมัติ")
        pay_cfg = load_payment_config()
        with st.form("pay_cfg_form"):
            pp_id = st.text_input("เบอร์โทรศัพท์พร้อมเพย์ (10 หลัก) หรือ เลขบัตรประชาชน (13 หลัก):", value=pay_cfg["promptpay_id"])
            acc_name = st.text_input("ชื่อบัญชีรับเงิน (ที่จะแสดงให้ลูกค้าเห็น):", value=pay_cfg["account_name"])
            bank_note = st.text_input("ข้อความแนะนำเพิ่มเติม:", value=pay_cfg["bank_note"])
            if st.form_submit_button("💾 บันทึกการตั้งค่าบัญชีรับเงิน", type="primary"):
                save_json_file(PAYMENT_CONFIG_FILE, {"promptpay_id": pp_id.strip(), "account_name": acc_name.strip(), "bank_note": bank_note.strip()})
                st.success("✅ บันทึกบัญชี PromptPay เรียบร้อยแล้ว!")
        
        st.markdown("#### ตัวอย่าง QR Code ที่สมาชิกจะเห็น:")
        c_t1, c_t2 = st.columns(2)
        c_t1.image(make_promptpay_qr_bytes(pp_id, 100.00), caption="QR รายเดือน 100.00 บาท", width=200)
        c_t2.image(make_promptpay_qr_bytes(pp_id, 1100.00), caption="QR รายปี 1,100.00 บาท", width=200)

    with tab_slips:
        st.subheader("🧾 รายการแจ้งโอนเงิน & สลิปจากสมาชิก")
        slips = load_json_file(SLIPS_DB_FILE, [])
        if not slips:
            st.info("ยังไม่มีรายการแจ้งโอนเงินเข้ามา")
        else:
            for idx, sl in enumerate(reversed(slips)):
                with st.expander(f"🧾 {sl['username']} — {sl['plan']} ({sl['submitted_at']}) [{sl['status']}]"):
                    st.image(base64.b64decode(sl["slip_b64"]), width=300)
                    col_s1, col_s2 = st.columns(2)
                    if col_s1.button("✅ อนุมัติสลิป & เปิดสิทธิ์ Pro", key=f"app_slip_{sl['id']}"):
                        db = load_users_db()
                        if sl["username"] in db:
                            days = 365 if sl["amount"] >= 1100 else 30
                            db[sl["username"]]["plan_type"] = "yearly" if days == 365 else "monthly"
                            db[sl["username"]]["expires_at"] = (datetime.datetime.now() + datetime.timedelta(days=days)).isoformat()
                            db[sl["username"]]["plan_label"] = f"Pro ({days} Days)"
                            save_users_db(db)
                        sl["status"] = "อนุมัติแล้ว ✅"
                        save_json_file(SLIPS_DB_FILE, slips)
                        st.success(f"อนุมัติสิทธิ์ให้ {sl['username']} เรียบร้อย!")
                        st.rerun()
                    if col_s2.button("❌ ปฏิเสธสลิป & ล็อกเป็นโหมดฟรี", key=f"rej_slip_{sl['id']}"):
                        db = load_users_db()
                        if sl["username"] in db:
                            db[sl["username"]]["plan_type"] = "free"
                            db[sl["username"]]["expires_at"] = datetime.datetime.now().isoformat()
                            db[sl["username"]]["plan_label"] = "Free Locked (สลิปไม่ผ่าน)"
                            save_users_db(db)
                        sl["status"] = "ปฏิเสธสลิป ❌"
                        save_json_file(SLIPS_DB_FILE, slips)
                        st.rerun()

    with tab_members:
        st.subheader("👥 รายชื่อสมาชิกทั้งหมดในระบบ")
        db = load_users_db()
        if not db:
            st.info("ยังไม่มีสมาชิกสมัครเข้ามาในระบบ")
        else:
            for uname, info in db.items():
                with st.expander(f"👤 {uname} ({info.get('provider', 'Direct')}) — เข้าล่าสุด: {info.get('last_login', '-')} | สถานะ: {info.get('plan_label')}"):
                    st.json(info)
                    c_a1, c_a2, c_a3 = st.columns(3)
                    if c_a1.button("➕ ต่ออายุรายเดือน (+30 วัน)", key=f"m_{uname}"):
                        db[uname]["plan_type"] = "monthly"
                        db[uname]["expires_at"] = (datetime.datetime.now() + datetime.timedelta(days=30)).isoformat()
                        db[uname]["plan_label"] = "Monthly Plan (100 THB)"
                        save_users_db(db)
                        st.rerun()
                    if c_a2.button("🌟 ต่ออายุรายปี (+365 วัน)", key=f"y_{uname}"):
                        db[uname]["plan_type"] = "yearly"
                        db[uname]["expires_at"] = (datetime.datetime.now() + datetime.timedelta(days=365)).isoformat()
                        db[uname]["plan_label"] = "Yearly Plan (1,100 THB)"
                        save_users_db(db)
                        st.rerun()
                    if c_a3.button("🔒 ล็อกเป็นโหมดฟรีทันที", key=f"r_{uname}"):
                        db[uname]["plan_type"] = "free"
                        db[uname]["expires_at"] = datetime.datetime.now().isoformat()
                        db[uname]["plan_label"] = "Free Locked"
                        save_users_db(db)
                        st.rerun()
