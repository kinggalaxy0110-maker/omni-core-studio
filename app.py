import streamlit as st
import json
import os
from datetime import datetime
from io import BytesIO
import qrcode
from google import genai

st.set_page_config(
    page_title="Omni-Core Studio v9.0",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

def get_secret(key_name):
    try:
        return st.secrets.get(key_name, "")
    except Exception:
        return ""

GEMINI_API_KEY = get_secret("GEMINI_KEY")
GROQ_API_KEY = get_secret("GROQ_KEY")

LOG_FILE = "access_logs.json"
USER_DB_FILE = "users_db.json"
ADMIN_USER = "godchad"
ADMIN_PASS = "Godchad0110"  # <-- เปลี่ยนรหัสผ่านแอดมินของเจ้าตรงนี้ได้เลย

def load_json(filepath, default_data):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default_data
    return default_data

def save_json(filepath, data):
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

if "user" not in st.session_state:
    st.session_state.user = None
if "tier" not in st.session_state:
    st.session_state.tier = "Free"
if "promptpay_id" not in st.session_state:
    st.session_state.promptpay_id = "0812345678"

def generate_qr(payload_text):
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(payload_text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

if not st.session_state.user:
    st.markdown("<h1 style='text-align: center;'>⚡ Omni-Core Studio v9.0</h1>", unsafe_allow_html=True)
    st.markdown("<p style='text-align: center; color: gray;'>ศูนย์บัญชาการปัญญาประดิษฐ์และแพลตฟอร์ม SaaS อัจฉริยะ</p>", unsafe_allow_html=True)
    st.divider()
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        tab_login, tab_register = st.tabs(["🔑 เข้าสู่ระบบ (Login)", "📝 สมัครสมาชิกใหม่ (Register)"])
        
        with tab_login:
            with st.form("login_form"):
                username = st.text_input("ชื่อผู้ใช้งาน (Username)", placeholder="กรอกชื่อผู้ใช้งานของคุณ")
                password = st.text_input("รหัสผ่าน (Password)", type="password", placeholder="กรอกรหัสผ่าน")
                submitted = st.form_submit_button("เข้าสู่ระบบทันที", use_container_width=True, type="primary")
                
                if submitted:
                    u_clean = username.strip()
                    if u_clean.lower() == ADMIN_USER:
                        if password == ADMIN_PASS:
                            st.session_state.user = "Godchad"
                            st.session_state.tier = "Admin / Master"
                            st.rerun()
                        else:
                            st.error("❌ รหัสผ่านผู้ดูแลระบบไม่ถูกต้อง!")
                    else:
                        users = load_json(USER_DB_FILE, {})
                        if u_clean in users and users[u_clean].get("password") == password:
                            st.session_state.user = u_clean
                            st.session_state.tier = users[u_clean].get("tier", "Free")
                            logs = load_json(LOG_FILE, [])
                            logs.append({"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "user": u_clean, "action": "login"})
                            save_json(LOG_FILE, logs)
                            st.rerun()
                        else:
                            st.error("❌ ไม่พบชื่อผู้ใช้นี้ หรือรหัสผ่านไม่ถูกต้อง (หากยังไม่เคยใช้งาน กรุณากดแท็บ 'สมัครสมาชิกใหม่' ด้านบน)")

        with tab_register:
            with st.form("register_form"):
                new_user = st.text_input("ตั้งชื่อผู้ใช้งาน (Username)", placeholder="เช่น somchai99 (ภาษาอังกฤษหรือตัวเลข)")
                new_pass = st.text_input("ตั้งรหัสผ่าน (Password)", type="password", placeholder="ตั้งรหัสผ่านอย่างน้อย 4 ตัวอักษร")
                reg_btn = st.form_submit_button("สมัครสมาชิกฟรีทันที", use_container_width=True, type="primary")
                
                if reg_btn:
                    u_new = new_user.strip()
                    users = load_json(USER_DB_FILE, {})
                    if len(u_new) < 3 or len(new_pass) < 4:
                        st.warning("⚠️ ชื่อผู้ใช้ต้องมีอย่างน้อย 3 ตัวอักษร และรหัสผ่านอย่างน้อย 4 ตัวอักษร")
                    elif u_new.lower() == ADMIN_USER or u_new in users:
                        st.error("❌ ชื่อผู้ใช้งานนี้ถูกใช้ไปแล้ว กรุณาเลือกชื่ออื่น")
                    else:
                        users[u_new] = {"password": new_pass, "tier": "Free", "created_at": datetime.now().strftime("%Y-%m-%d")}
                        save_json(USER_DB_FILE, users)
                        st.success(f"🎉 สมัครสมาชิกสำเร็จ! คุณสามารถสลับไปแท็บ 'เข้าสู่ระบบ' แล้วใช้ชื่อ '{u_new}' ล็อกอินได้ทันที")
    st.stop()

with st.sidebar:
    st.title("⚡ Omni-Core v9.0")
    st.success(f"ผู้ใช้งาน: **{st.session_state.user}**\n\nระดับสิทธิ์: **{st.session_state.tier}**")
    
    menu = st.radio(
        "เลือกศูนย์ปฏิบัติการ:",
        [
            "🧠 1. AI Command Center (Gemini)",
            "💎 2. อัปเกรดแพ็กเกจ (100 / 1,100 บาท)",
            "🛡️ 3. ศูนย์ควบคุมผู้ดูแล (Admin & Telemetry)"
        ]
    )
    st.divider()
    if st.button("ออกจากระบบ (Logout)", use_container_width=True):
        st.session_state.user = None
        st.rerun()

if menu == "🧠 1. AI Command Center (Gemini)":
    st.header("🧠 ศูนย์สั่งการปัญญาประดิษฐ์ (Gemini AI)")
    if not GEMINI_API_KEY:
        st.warning("⚠️ ยังไม่พบ GEMINI_KEY ในระบบ Secrets กรุณาตั้งค่าใน Streamlit Cloud Settings")
    
    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if prompt := st.chat_input("พิมพ์คำสั่งหรือคำถามที่ต้องการให้ AI วิเคราะห์..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            try:
                client = genai.Client(api_key=GEMINI_API_KEY)
                response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
                reply = response.text
                st.markdown(reply)
                st.session_state.messages.append({"role": "assistant", "content": reply})
            except Exception as e:
                st.error(f"เกิดข้อผิดพลาดในการเชื่อมต่อ AI: {e}")

elif menu == "💎 2. อัปเกรดแพ็กเกจ (100 / 1,100 บาท)":
    st.header("💎 เลือกระดับขุมพลังสมาชิก Omni-Core")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.info("### 🆓 แพ็กเกจเริ่มต้น\n**0 บาท / ตลอดชีพ**\n- ใช้งาน AI พื้นฐาน\n- รองรับบน iPad PWA")
    with col2:
        st.success("### ⚡ แพ็กเกจรายเดือน\n**100 บาท / เดือน**\n- ปลดล็อก AI ความเร็วสูง\n- ไม่จำกัดรอบการสนทนา")
        qr_100 = generate_qr(f"PROMPTPAY:{st.session_state.promptpay_id}|AMOUNT:100.00")
        st.image(qr_100, caption="สแกนชำระ 100 บาท", width=180)
    with col3:
        st.warning("### 👑 แพ็กเกจรายปี (คุ้มสุด)\n**1,100 บาท / ปี**\n- ประหยัดทันที 100 บาท\n- สิทธิ์เข้าถึงฟีเจอร์ใหม่ก่อนใคร")
        qr_1100 = generate_qr(f"PROMPTPAY:{st.session_state.promptpay_id}|AMOUNT:1100.00")
        st.image(qr_1100, caption="สแกนชำระ 1,100 บาท", width=180)

    st.divider()
    st.subheader("📤 แนบสลิปยืนยันการโอนเงิน")
    slip = st.file_uploader("อัปโหลดรูปภาพสลิปโอนเงิน (JPG/PNG)", type=["jpg", "jpeg", "png"])
    if slip:
        st.success("✅ ได้รับสลิปเรียบร้อยแล้ว! กรุณาส่งสลิปและแจ้งชื่อ Username ให้แอดมิน (Godchad) เพื่ออนุมัติสิทธิ์")

elif menu == "🛡️ 3. ศูนย์ควบคุมผู้ดูแล (Admin & Telemetry)":
    st.header("🛡️ ศูนย์ควบคุมผู้ดูแลระบบ (Godchad Command)")
    if st.session_state.user.lower() != ADMIN_USER:
        st.error("⛔ เฉพาะผู้ดูแลระบบสูงสุด (Godchad) เท่านั้นที่เข้าถึงหน้านี้ได้")
    else:
        st.subheader("💳 ตั้งค่าบัญชีรับเงิน PromptPay")
        new_pp = st.text_input("เบอร์โทรศัพท์ หรือ เลขบัตรประชาชน PromptPay", value=st.session_state.promptpay_id)
        if st.button("บันทึกเบอร์รับเงิน"):
            st.session_state.promptpay_id = new_pp
            st.success(f"อัปเดตบัญชีรับเงินเป็น {new_pp} เรียบร้อย!")
            
        st.divider()
        st.subheader("👑 อนุมัติสิทธิ์สมาชิก (Manual Slip Verification)")
        users = load_json(USER_DB_FILE, {})
        st.write(f"รายชื่อสมาชิกในระบบทั้งหมด: **{list(users.keys())}**")
        target_user = st.text_input("ชื่อผู้ใช้งานที่ต้องการอนุมัติ (ต้องตรงกับรายชื่อด้านบน)")
        target_tier = st.selectbox("เลือกแพ็กเกจ", ["Monthly (100 THB)", "Yearly (1,100 THB)", "Free"])
        if st.button("ยืนยันอัปเกรดสิทธิ์"):
            if target_user.strip() in users:
                users[target_user.strip()]["tier"] = target_tier
                save_json(USER_DB_FILE, users)
                st.success(f"✅ อัปเกรดผู้ใช้ {target_user} เป็น {target_tier} สำเร็จ!")
            else:
                st.error("❌ ไม่พบชื่อผู้ใช้งานนี้ในระบบ (ให้ลูกค้ากดสมัครสมาชิกก่อน)")

        st.divider()
        st.subheader("📊 บันทึกการเข้าใช้งานระบบ (Telemetry Logs)")
        logs = load_json(LOG_FILE, [])
        st.json(logs)
