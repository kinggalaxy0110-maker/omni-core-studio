import streamlit as st
import json
import os
import requests
from datetime import datetime
from io import BytesIO
import qrcode
from google import genai
from docx import Document
import pypdf
import openpyxl

# ==========================================
# 1. ตั้งค่าหน้าจอหลัก (Page Configuration)
# ==========================================
st.set_page_config(
    page_title="Omni-Core Studio v9.0 | Rider SaaS Platform",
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

# ==========================================
# 2. ระบบฐานข้อมูล และ ข้อมูลผู้ดูแลระบบ
# ==========================================
LOG_FILE = "access_logs.json"
USER_DB_FILE = "users_db.json"
ADMIN_USER = "godchad"
ADMIN_PASS = "Godchad0110"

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

# ==========================================
# 3. หน่วยความจำ Session State
# ==========================================
if "user" not in st.session_state:
    st.session_state.user = None
if "tier" not in st.session_state:
    st.session_state.tier = "Free"
if "promptpay_id" not in st.session_state:
    st.session_state.promptpay_id = "0967107409"  # <-- เปลี่ยนเป็นเบอร์พร้อมเพย์ของเจ้า
if "chat_rooms" not in st.session_state:
    st.session_state.chat_rooms = {"แชทใหม่ (New Chat)": []}
if "current_room" not in st.session_state:
    st.session_state.current_room = "แชทใหม่ (New Chat)"

# ==========================================
# 4. ฟังก์ชันเครื่องมือเสริม (QR, อ่านไฟล์, สร้าง Word)
# ==========================================
def generate_qr(payload_text):
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(payload_text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def extract_text_from_file(uploaded_file):
    ext = uploaded_file.name.split(".")[-1].lower()
    text = ""
    try:
        if ext == "pdf":
            reader = pypdf.PdfReader(uploaded_file)
            for page in reader.pages:
                text += (page.extract_text() or "") + "\n"
        elif ext == "docx":
            doc = Document(uploaded_file)
            text = "\n".join([p.text for p in doc.paragraphs])
        elif ext == "xlsx":
            wb = openpyxl.load_workbook(uploaded_file, data_only=True)
            for sheet in wb.sheetnames:
                ws = wb[sheet]
                for row in ws.iter_rows(values_only=True):
                    text += " | ".join([str(c) if c is not None else "" for c in row]) + "\n"
        elif ext == "txt":
            text = uploaded_file.read().decode("utf-8", errors="ignore")
    except Exception as e:
        text = f"[ไม่สามารถอ่านไฟล์ได้: {e}]"
    return text[:25000]

def create_word_doc(content_text):
    doc = Document()
    doc.add_heading("Omni-Core Studio v9.0 - AI Output", level=1)
    for line in content_text.split("\n"):
        doc.add_paragraph(line)
    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.getvalue()

def call_ai_engine(prompt_text, engine_choice, fast_mode=False):
    sys_instruction = "ตอบให้กระชับ ตรงประเด็น รวดเร็ว" if fast_mode else "คุณคือมาสไรเดอร์ สุดยอดปราชญ์และผู้เชี่ยวชาญทุกสาขา ตอบอย่างละเอียด ลึกซึ้ง และนำไปใช้ได้จริง"
    
    if "Gemini" in engine_choice:
        if not GEMINI_API_KEY:
            return "⚠️ กรุณาตั้งค่า GEMINI_KEY ใน Streamlit Cloud Secrets ก่อนใช้งาน"
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=f"{sys_instruction}\n\nคำสั่งผู้ใช้:\n{prompt_text}"
        )
        return response.text
    else:
        if not GROQ_API_KEY:
            return "⚠️ กรุณาตั้งค่า GROQ_KEY ใน Streamlit Cloud Secrets ก่อนใช้งาน"
        headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
        payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": [
                {"role": "system", "content": sys_instruction},
                {"role": "user", "content": prompt_text}
            ],
            "temperature": 0.7
        }
        res = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload, timeout=60)
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"]

# ==========================================
# 5. ประตูเข้าสู่ระบบ & สมัครสมาชิก (Authentication Gate)
# ==========================================
if not st.session_state.user:
    st.markdown("<h1 style='text-align: center;'>⚡ Omni-Core Studio v9.0 | Rider SaaS Platform</h1>", unsafe_allow_html=True)
    st.markdown("<p style='text-align: center; color: gray;'>ศูนย์บัญชาการปัญญาประดิษฐ์และแพลตฟอร์มสร้างเอกสารอัจฉริยะ</p>", unsafe_allow_html=True)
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
                            st.session_state.tier = "เจ้าของระบบ (Omni-Access ฟรีตลอดชีพ)"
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
                            st.error("❌ ไม่พบชื่อผู้ใช้นี้ หรือรหัสผ่านไม่ถูกต้อง (กรุณากดแท็บ 'สมัครสมาชิกใหม่' หากยังไม่เคยสมัคร)")

        with tab_register:
            with st.form("register_form"):
                new_user = st.text_input("ตั้งชื่อผู้ใช้งาน (Username)", placeholder="เช่น somchai99")
                new_pass = st.text_input("ตั้งรหัสผ่าน (Password)", type="password", placeholder="อย่างน้อย 4 ตัวอักษร")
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
                        st.success(f"🎉 สมัครสำเร็จ! สลับไปแท็บ 'เข้าสู่ระบบ' แล้วใช้ชื่อ '{u_new}' ล็อกอินได้เลย")
    st.stop()

# ==========================================
# 6. แถบควบคุมด้านข้าง (Rider Command Sidebar)
# ==========================================
users_data = load_json(USER_DB_FILE, {})

with st.sidebar:
    st.markdown(f"### ⚡ {st.session_state.user}")
    st.caption(f"👑 {st.session_state.tier}")
    st.metric("👥 จำนวนสมาชิกทั้งหมดในระบบ", f"{len(users_data)} คน")
    
    if st.button("🚪 ออกจากระบบ", use_container_width=True):
        st.session_state.user = None
        st.rerun()
        
    st.divider()
    st.markdown("### 💬 ห้องสนทนา (ไม่จำกัด)")
    if st.button("➕ New Chat (สร้างแชทใหม่)", use_container_width=True, type="primary"):
        new_room_name = f"ห้องแชท #{len(st.session_state.chat_rooms) + 1} ({datetime.now().strftime('%H:%M')})"
        st.session_state.chat_rooms[new_room_name] = []
        st.session_state.current_room = new_room_name
        st.rerun()
        
    room_list = list(st.session_state.chat_rooms.keys())
    selected_room = st.selectbox("เลือกประวัติแชท:", room_list, index=room_list.index(st.session_state.current_room))
    st.session_state.current_room = selected_room

    st.divider()
    st.markdown("### 🛠️ เลือกโมดูลปฏิบัติการ:")
    module = st.selectbox(
        "โมดูล:",
        [
            "1. แชทมาสไรเดอร์ + สร้างไฟล์งานอัตโนมัติ",
            "2. อัปเกรดแพ็กเกจ (100 / 1,100 บาท)",
            "3. ศูนย์ควบคุมแอดมิน (อนุมัติสิทธิ์ & ตั้งค่า)"
        ],
        label_visibility="collapsed"
    )

    if module == "1. แชทมาสไรเดอร์ + สร้างไฟล์งานอัตโนมัติ":
        st.markdown("### ⚡ เครื่องยนต์ประมวลผล:")
        engine = st.radio(
            "เลือกสมองกล:",
            ["Gemini 2.5 Flash (65K Output)", "Groq (Llama 3.3 ความเร็วสูง)"],
            label_visibility="collapsed"
        )
        export_word = st.checkbox("📄 แนบปุ่มโหลดไฟล์ Word (.docx) ใต้คำตอบ", value=True)
        fast_mode = st.toggle("⚡ โหมดตอบไว", value=False)
        
        st.markdown("### 📂 อัปโหลดไฟล์งาน (PDF, DOCX, XLSX, TXT)")
        uploaded_doc = st.file_uploader("อัปโหลดเอกสารให้ AI วิเคราะห์", type=["pdf", "docx", "xlsx", "txt"], label_visibility="collapsed")

# ==========================================
# 7. พื้นที่แสดงผลหลัก (Main Workspace)
# ==========================================
if st.session_state.user.lower() == ADMIN_USER:
    st.info(f"📡 เรดาร์แจ้งเตือนเจ้าของแอป: สมาชิกในระบบทั้งหมด {len(users_data)} คน")

st.markdown("# ⚡ Omni-Core Studio v9.0 | Rider SaaS Platform")
st.caption(f"ห้องแชทปัจจุบัน: 💬 {st.session_state.current_room} | โมดูล: 🛠️ {module}")

if module == "1. แชทมาสไรเดอร์ + สร้างไฟล์งานอัตโนมัติ":
    messages = st.session_state.chat_rooms[st.session_state.current_room]
    
    for idx, msg in enumerate(messages):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and export_word:
                doc_bytes = create_word_doc(msg["content"])
                st.download_button(
                    label="📥 ดาวน์โหลดเป็นไฟล์ Word (.docx)",
                    data=doc_bytes,
                    file_name=f"OmniCore_Output_{idx+1}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    key=f"dl_{st.session_state.current_room}_{idx}"
                )

    if prompt := st.chat_input("คุยได้ทุกเรื่องกับมาสไรเดอร์ หรือสั่งสร้างเอกสารจากไฟล์ที่อัปโหลด..."):
        file_context = ""
        display_prompt = prompt
        if uploaded_doc is not None:
            extracted = extract_text_from_file(uploaded_doc)
            file_context = f"\n\n[เนื้อหาจากไฟล์แนบ '{uploaded_doc.name}']:\n{extracted}\n"
            display_prompt = f"📎 *(แนบไฟล์: {uploaded_doc.name})*\n\n{prompt}"

        messages.append({"role": "user", "content": display_prompt})
        with st.chat_message("user"):
            st.markdown(display_prompt)

        with st.chat_message("assistant"):
            with st.spinner("⚡ กำลังประมวลผลด้วยขุมพลังมาสไรเดอร์..."):
                try:
                    reply = call_ai_engine(prompt + file_context, engine, fast_mode)
                    st.markdown(reply)
                    messages.append({"role": "assistant", "content": reply})
                    if export_word:
                        doc_bytes = create_word_doc(reply)
                        st.download_button(
                            label="📥 ดาวน์โหลดเป็นไฟล์ Word (.docx)",
                            data=doc_bytes,
                            file_name=f"OmniCore_Output_{len(messages)}.docx",
                            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            key=f"dl_new_{len(messages)}"
                        )
                except Exception as e:
                    st.error(f"เกิดข้อผิดพลาดในการเชื่อมต่อ AI: {e}")

elif module == "2. อัปเกรดแพ็กเกจ (100 / 1,100 บาท)":
    st.subheader("💎 ยกระดับสิทธิ์การใช้งาน Omni-Core Studio")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.info("### 🆓 แพ็กเกจเริ่มต้น\n**0 บาท / ตลอดชีพ**\n- ใช้งาน AI พื้นฐาน\n- รองรับบน iPad PWA")
    with c2:
        st.success("### ⚡ แพ็กเกจรายเดือน\n**100 บาท / เดือน**\n- ปลดล็อก AI เต็มกำลัง\n- สร้างไฟล์ Word ไม่จำกัด")
        st.image(generate_qr(f"PROMPTPAY:{st.session_state.promptpay_id}|AMOUNT:100.00"), caption="สแกนชำระ 100 บาท", width=180)
    with c3:
        st.warning("### 👑 แพ็กเกจรายปี (คุ้มสุด)\n**1,100 บาท / ปี**\n- ประหยัดทันที 100 บาท\n- สิทธิ์เข้าถึงฟีเจอร์ใหม่ก่อนใคร")
        st.image(generate_qr(f"PROMPTPAY:{st.session_state.promptpay_id}|AMOUNT:1100.00"), caption="สแกนชำระ 1,100 บาท", width=180)

    st.divider()
    slip = st.file_uploader("📤 แนบสลิปยืนยันการโอนเงิน (JPG/PNG)", type=["jpg", "jpeg", "png"])
    if slip:
        st.success("✅ ได้รับสลิปเรียบร้อยแล้ว! กรุณาส่งสลิปและแจ้งชื่อ Username ให้แอดมิน (Godchad) เพื่ออนุมัติสิทธิ์")

elif module == "3. ศูนย์ควบคุมแอดมิน (อนุมัติสิทธิ์ & ตั้งค่า)":
    st.subheader("🛡️ ศูนย์ควบคุมผู้ดูแลระบบสูงสุด (Godchad Command)")
    if st.session_state.user.lower() != ADMIN_USER:
        st.error("⛔ เฉพาะเจ้าของระบบ (Godchad) เท่านั้นที่เข้าถึงหน้านี้ได้")
    else:
        new_pp = st.text_input("💳 ตั้งค่าเบอร์โทรศัพท์ / เลขพร้อมเพย์รับเงิน", value=st.session_state.promptpay_id)
        if st.button("บันทึกเบอร์รับเงิน"):
            st.session_state.promptpay_id = new_pp
            st.success(f"อัปเดตบัญชีรับเงินเป็น {new_pp} เรียบร้อย!")

        st.divider()
        st.markdown("### 👑 อนุมัติสิทธิ์สมาชิก (กดอนุมัติผ่าน iPad ได้ทันที)")
        users = load_json(USER_DB_FILE, {})
        st.write(f"รายชื่อสมาชิกที่สมัครเข้ามา: **{list(users.keys())}**")
        target_user = st.text_input("พิมพ์ชื่อ Username ของลูกค้าที่ต้องการอนุมัติ")
        target_tier = st.selectbox("เลือกแพ็กเกจ", ["Monthly (100 THB)", "Yearly (1,100 THB)", "Free"])
        if st.button("ยืนยันอัปเกรดสิทธิ์ทันที", type="primary"):
            if target_user.strip() in users:
                users[target_user.strip()]["tier"] = target_tier
                save_json(USER_DB_FILE, users)
                st.success(f"✅ อัปเกรดสิทธิ์ให้ {target_user} เป็น {target_tier} สำเร็จ!")
            else:
                st.error("❌ ไม่พบชื่อผู้ใช้นี้ในระบบ")

        st.divider()
        st.markdown("### 📊 บันทึกการเข้าใช้งานระบบ (Telemetry Logs)")
        st.json(load_json(LOG_FILE, []))
