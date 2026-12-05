import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
from datetime import datetime, timezone
import uuid, io, os
from dotenv import load_dotenv
load_dotenv()

from database import init_db, create_user, get_user, verify_user, save_project, list_projects, get_project, delete_project, log_event, list_events, save_photo_record, list_photo_records, get_photo_record, delete_photo_record
from security import (derive_key, encrypt_bytes, decrypt_bytes, hash_password, verify_password, totp_provisioning_uri,
                      make_totp_secret, encrypt_totp_secret, decrypt_totp_secret, verify_totp,
                      make_recovery_codes, hash_recovery_code, verify_recovery_code,
                      validate_password, sha256_bytes)
from documents import build_project_pdf, build_portfolio_pdf, base_story, make_pdf, add_signature_block
from backup import create_backup, restore_backup

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Fraximus Secure Journal", page_icon="💙", layout="wide")
init_db()

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cinzel:wght@400;500;600;700&display=swap');
.stApp {background:linear-gradient(135deg,#06152c 0%,#071a36 55%,#0b2545 100%); color:#f5f0e6;}
[data-testid="stSidebar"] {background:#061329; border-right:1px solid #9d7b28;}
h1,h2,h3,.cinzel {font-family:'Cinzel',serif!important;color:#d4af37!important;font-style:italic;}
p, label, .stMarkdown {color:#f5f0e6;}
div[data-testid="stMetric"] {background:#102f50;padding:16px;border:1px solid #8c702d;border-radius:12px;}
.stButton>button,.stDownloadButton>button {background:#d4af37;color:#071a36;border:0;border-radius:9px;font-weight:700;}
.stTextInput input,.stTextArea textarea,.stSelectbox div[data-baseweb="select"] {background:#102f50;color:#f5f0e6;}
hr {border-color:#8c702d;}
.small-note {color:#c9d4e2;font-size:.85rem;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

def logo():
    p = ROOT/"assets"/"fraximus_logo.png"
    if p.exists():
        st.image(str(p), width=180)

def audit(uid, action, detail=""):
    log_event(uid, action, detail)

def auth_screen():
    logo()
    st.markdown("<h1 style='text-align:center'>FRAXIMUS</h1><p style='text-align:center;color:#d4af37'>PRIVATE INTELLIGENCE & PROJECT JOURNAL</p>", unsafe_allow_html=True)
    st.subheader("Administrator sign in")
    st.caption("Private administrator access. Public account registration and email verification are disabled.")
    identity = st.text_input("Administrator email", value=os.getenv("ADMIN_EMAIL", "franciskimani764@gmail.com"), key="login_identity")
    password = st.text_input("Password", type="password", key="login_password")
    if st.button("Sign in", key="login_btn"):
        normalized = identity.strip().lower()
        from database import login_is_locked, record_login_failure, clear_login_failures
        if login_is_locked(normalized):
            st.error("Too many unsuccessful attempts. Try again in 15 minutes.")
        else:
            user = get_user(normalized)
            if user and verify_password(password, user["password_hash"]):
                try:
                    key = derive_key(password, bytes.fromhex(user["kdf_salt"]))
                except Exception:
                    st.error("Unable to unlock this journal. Check your password and account configuration.")
                    return
                clear_login_failures(normalized)
                st.session_state.pending_user = user["id"]
                st.session_state.pending_key = key
                st.session_state.pending_totp = bool(user["totp_enabled"])
                st.session_state.pending_identity = normalized
                if user["totp_enabled"]:
                    st.rerun()
                else:
                    st.session_state.user_id = user["id"]
                    st.session_state.crypto_key = key
                    st.session_state.last_activity = __import__("time").time()
                    st.session_state.pop("pending_user", None)
                    st.session_state.pop("pending_key", None)
                    st.session_state.pop("pending_totp", None)
                    st.session_state.pop("pending_identity", None)
                    audit(user["id"], "login", "Password verified")
                    st.rerun()
            else:
                record_login_failure(normalized)
                st.error("Login could not be verified. Check your email and password.")
    if st.session_state.get("pending_user") and st.session_state.get("pending_totp"):
        st.info("Enter your authenticator code. If you cannot access your authenticator, use one unused recovery code.")
        token = st.text_input("Authenticator or recovery code", key="login_2fa_code")
        if st.button("Verify and unlock", key="verify_2fa_btn"):
            from database import consume_recovery_code, login_is_locked, record_login_failure, clear_login_failures
            from security import decrypt_totp_secret
            user = get_user_by_id(st.session_state.pending_user)
            valid = False
            entered = token.strip()
            if login_is_locked(user["email"]):
                st.error("Too many unsuccessful verification attempts. Try again in 15 minutes.")
                return
            if len(entered) == 6 and entered.isdigit():
                try:
                    secret = decrypt_totp_secret(st.session_state.pending_key, user["totp_secret"])
                    valid = verify_totp(secret, entered)
                except Exception:
                    valid = False
            if not valid and entered:
                valid = consume_recovery_code(user["id"], entered)
            if valid:
                clear_login_failures(user["email"])
                st.session_state.user_id = user["id"]
                st.session_state.crypto_key = st.session_state.pending_key
                st.session_state.last_activity = __import__("time").time()
                st.session_state.pop("pending_user", None)
                st.session_state.pop("pending_key", None)
                st.session_state.pop("pending_totp", None)
                audit(user["id"], "login", "Password and second factor verified")
                st.rerun()
            else:
                record_login_failure(user["email"])
                st.error("Code not accepted. Check the code or use an unused recovery code.")


def get_user_by_id(uid):
    from database import get_user_by_id as _get
    return _get(uid)

def show_dashboard(uid):
    projects = list_projects(uid)
    df = pd.DataFrame(projects)
    st.markdown("<h1>Fraximus Secure Journal</h1>", unsafe_allow_html=True)
    st.caption("Private Intelligence & Project Journal")
    cols = st.columns(4)
    active = sum(1 for p in projects if p["status"] == "ACTIVE")
    completed = sum(1 for p in projects if p["status"] == "COMPLETED")
    high = sum(1 for p in projects if p["priority"] == "HIGH")
    photos = len(list_photo_records(uid))
    for c, label, val in zip(cols, ["Total projects","Active projects","Completed","Attached photographs"], [len(projects),active,completed,photos]):
        c.metric(label, val)
    if projects:
        c1,c2 = st.columns(2)
        with c1:
            st.plotly_chart(px.pie(df, names="category", title="Projects by category", hole=.45), use_container_width=True)
        with c2:
            st.plotly_chart(px.bar(df, x="priority", title="Priority distribution", color="priority"), use_container_width=True)
        st.subheader("Recent projects")
        st.dataframe(df[["code","title","category","priority","status","created_at"]].head(10), use_container_width=True, hide_index=True)
    else:
        st.info("Your journal is ready. Create your first project to populate the dashboard.")

def project_form(uid, key):
    st.header("Create or update project")
    with st.form("project_form"):
        code = st.text_input("Project code (e.g. AIR-001)")
        title = st.text_input("Project title")
        category = st.selectbox("Category", ["AIRPORT","HOTEL","RECREATION","LOGISTICS","FINTECH","REAL ESTATE","TECHNOLOGY","OTHER"])
        priority = st.selectbox("Priority", ["HIGH","MEDIUM","LOW"])
        status = st.selectbox("Status", ["ACTIVE","PLANNING","ON HOLD","COMPLETED","ARCHIVED"])
        description = st.text_area("Description")
        notes = st.text_area("Confidential notes")
        submitted = st.form_submit_button("Save project")
    if submitted:
        if not code.strip() or not title.strip():
            st.error("Project code and title are required.")
        else:
            enc_notes = encrypt_bytes(key, notes.encode()) if notes else b""
            enc_desc = encrypt_bytes(key, description.encode()) if description else b""
            ok = save_project(uid, code.strip().upper(), title.strip(), category, priority, status, enc_desc, enc_notes)
            if ok:
                audit(uid, "project_saved", code.upper())
                st.success("Project saved.")
                st.rerun()
            else: st.error("That project code already exists. Use a unique code.")

def directory(uid, key):
    st.header("Project directory")
    projects = list_projects(uid)
    q = st.text_input("Search project code or title")
    cat = st.selectbox("Filter category", ["ALL","AIRPORT","HOTEL","RECREATION","LOGISTICS","FINTECH","REAL ESTATE","TECHNOLOGY","OTHER"])
    status = st.selectbox("Filter status", ["ALL","ACTIVE","PLANNING","ON HOLD","COMPLETED","ARCHIVED"])
    filtered = [p for p in projects if (q.lower() in (p["code"]+" "+p["title"]).lower()) and (cat=="ALL" or p["category"]==cat) and (status=="ALL" or p["status"]==status)]
    if not filtered: st.info("No matching projects.")
    for p in filtered:
        with st.expander(f'{p["code"]} · {p["title"]} — {p["status"]}'):
            st.write(f'Category: {p["category"]} | Priority: {p["priority"]} | Created: {p["created_at"]}')
            desc = decrypt_bytes(key, p["description"]).decode() if p["description"] else ""
            notes = decrypt_bytes(key, p["notes"]).decode() if p["notes"] else ""
            st.write(desc)
            st.text_area("Confidential notes", notes, key=f'notes_{p["id"]}', disabled=True)
            photos = list_photo_records(uid, p["id"])
            if photos:
                pc = st.columns(3)
                for i, ph in enumerate(photos):
                    raw = decrypt_bytes(key, ph["ciphertext"])
                    pc[i%3].image(raw, caption=ph["caption"] or ph["filename"], use_container_width=True)
            st.divider()
            with st.form(f'edit_{p["id"]}'):
                new_title = st.text_input("Title", p["title"])
                new_status = st.selectbox("Status", ["ACTIVE","PLANNING","ON HOLD","COMPLETED","ARCHIVED"], index=["ACTIVE","PLANNING","ON HOLD","COMPLETED","ARCHIVED"].index(p["status"]))
                new_priority = st.selectbox("Priority", ["HIGH","MEDIUM","LOW"], index=["HIGH","MEDIUM","LOW"].index(p["priority"]))
                new_desc = st.text_area("Description", desc)
                new_notes = st.text_area("Confidential notes", notes)
                save = st.form_submit_button("Update")
            if save:
                save_project(uid,p["code"],new_title,p["category"],new_priority,new_status,
                             encrypt_bytes(key,new_desc.encode()),encrypt_bytes(key,new_notes.encode()),project_id=p["id"])
                audit(uid,"project_updated",p["code"]); st.success("Updated."); st.rerun()
            if st.button("Export investor / project PDF", key=f'pdf_{p["id"]}'):
                pdf = build_project_pdf(p, desc, notes, photos, key, include_notes=False, include_photos=True)
                st.download_button("Download PDF", pdf, file_name=f'{p["code"]}_Fraximus_Report.pdf', mime="application/pdf", key=f'dl_{p["id"]}')
            if st.button("Delete project permanently", key=f'del_{p["id"]}'):
                st.session_state.confirm_delete = p["id"]
            if st.session_state.get("confirm_delete")==p["id"]:
                st.warning("Confirm permanent deletion?")
                if st.button("Confirm delete", key=f'confirm_{p["id"]}'):
                    delete_project(uid,p["id"]); audit(uid,"project_deleted",p["code"]); st.session_state.confirm_delete=None; st.rerun()

def photo_page(uid, key):
    st.header("Photograph capture & gallery")
    projects = list_projects(uid)
    if not projects:
        st.info("Create a project first."); return
    lookup = {f'{p["code"]} — {p["title"]}':p for p in projects}
    selected = st.selectbox("Attach to project", list(lookup))
    p = lookup[selected]
    camera = st.camera_input("Take a photograph")
    upload = st.file_uploader("Or upload an image", type=["png","jpg","jpeg","webp"])
    caption = st.text_input("Photograph caption")
    source = camera or upload
    if source and st.button("Encrypt and attach photograph"):
        raw = source.getvalue()
        if len(raw) > 12*1024*1024:
            st.error("Image exceeds the 12 MB limit.")
        else:
            enc = encrypt_bytes(key, raw)
            save_photo_record(uid,p["id"],source.name if hasattr(source,"name") else "camera.jpg",caption,enc)
            audit(uid,"photo_attached",p["code"]); st.success("Photograph encrypted and attached."); st.rerun()
    st.subheader("Stored photographs")
    for ph in list_photo_records(uid):
        with st.expander(f'{ph["filename"]} · {ph["caption"]}'):
            st.image(decrypt_bytes(key,ph["ciphertext"]), use_container_width=True)
            if st.button("Delete photograph", key=f'phdel_{ph["id"]}'):
                delete_photo_record(uid,ph["id"]); audit(uid,"photo_deleted",ph["filename"]); st.rerun()

def security_page(uid, key, user):
    st.header("Security settings")
    st.write("Account:", user["username"], "·", user["email"])
    if not user["totp_enabled"]:
        if st.button("Set up authenticator-app 2FA"):
            secret = make_totp_secret()
            encrypted = encrypt_totp_secret(key, secret)
            from database import set_totp_secret
            set_totp_secret(uid, encrypted)
            st.session_state.totp_setup_secret = secret
        if st.session_state.get("totp_setup_secret"):
            import qrcode
            uri = totp_provisioning_uri(st.session_state.totp_setup_secret, user["email"], issuer="Fraximus Secure Journal")
            img = qrcode.make(uri); b=io.BytesIO(); img.save(b,format="PNG")
            st.image(b.getvalue(), width=180)
            st.code(st.session_state.totp_setup_secret)
            token = st.text_input("Enter authenticator code to activate")
            if st.button("Activate 2FA"):
                if verify_totp(st.session_state.totp_setup_secret,token):
                    from database import enable_totp
                    enable_totp(uid)
                    codes = make_recovery_codes()
                    from database import replace_recovery_codes
                    replace_recovery_codes(uid,[hash_recovery_code(x) for x in codes])
                    st.session_state.recovery_codes = codes
                    st.session_state.pop("totp_setup_secret",None)
                    st.success("2FA enabled.")
                    st.rerun()
                else: st.error("Code not accepted.")
    else:
        st.success("Authenticator-app 2FA is enabled.")
    if st.session_state.get("recovery_codes"):
        st.warning("Save these recovery codes now. They are shown only once.")
        st.code("\n".join(st.session_state.recovery_codes))
    st.caption("Email verification is disabled in this single-administrator edition. Authenticator-app 2FA is optional and works offline after enrollment. Recovery codes can each be used once.")

def export_page(uid, key):
    st.header("Portfolio exports")
    projects = list_projects(uid)
    if not projects: st.info("No projects to export."); return
    include_notes = st.checkbox("Include confidential notes (not recommended for investor copies)", value=False)
    include_photos = st.checkbox("Include photographs", value=True)
    watermark = st.checkbox("Include Fraximus logo watermark", value=True)
    selected = st.multiselect("Projects", [p["code"] for p in projects], default=[p["code"] for p in projects])
    if st.button("Generate portfolio PDF"):
        rows=[]
        for p in projects:
            if p["code"] in selected:
                desc=decrypt_bytes(key,p["description"]).decode() if p["description"] else ""
                notes=decrypt_bytes(key,p["notes"]).decode() if p["notes"] else ""
                ph=list_photo_records(uid,p["id"]) if include_photos else []
                rows.append((p,desc,notes,ph))
        pdf=build_portfolio_pdf(rows, key, include_notes, watermark)
        audit(uid,"portfolio_pdf_export",f"{len(rows)} projects")
        st.download_button("Download portfolio PDF",pdf,"Fraximus_Portfolio.pdf","application/pdf")

def main():
    if "user_id" not in st.session_state:
        auth_screen()
        return
    import time
    now = time.time()
    last = st.session_state.get("last_activity", now)
    if now - last > 1800:
        for k in ["user_id", "crypto_key", "last_activity", "pending_user", "pending_key", "pending_totp"]:
            st.session_state.pop(k, None)
        st.warning("Your session expired after 30 minutes of inactivity. Please sign in again.")
        auth_screen()
        return
    st.session_state.last_activity = now
    uid=st.session_state.user_id
    key=st.session_state.crypto_key
    user=get_user_by_id(uid)
    with st.sidebar:
        logo()
        st.markdown("<h2>FRAXIMUS</h2>",unsafe_allow_html=True)
        page=st.radio("Navigation",["Dashboard","New Project","Project Directory","Photograph Gallery","Analytics & Exports","Sign & Export","Backup & Restore","Security Settings"])
        st.caption(f'Signed in as {user["username"]}')
        if st.button("Secure logout"):
            for k in ["user_id","crypto_key","last_activity","pending_user","pending_key","pending_totp","pending_identity"]:
                st.session_state.pop(k,None)
            st.rerun()
    if page=="Dashboard": show_dashboard(uid)
    elif page=="New Project": project_form(uid,key)
    elif page=="Project Directory": directory(uid,key)
    elif page=="Photograph Gallery": photo_page(uid,key)
    elif page=="Analytics & Exports": export_page(uid,key)
    elif page=="Sign & Export": sign_export_page(uid,key)
    elif page=="Security Settings": security_page(uid,key,user)
    elif page=="Backup & Restore":
        st.header("Encrypted backup & restore")
        if st.button("Create encrypted backup"):
            path=create_backup(uid,key)
            audit(uid,"backup_created",Path(path).name)
            st.success("Backup created.")
            st.download_button("Download backup",Path(path).read_bytes(),Path(path).name,"application/octet-stream")
        uploaded=st.file_uploader("Restore Fraximus backup",type=["fjbackup"])
        if uploaded and st.button("Restore backup into current account"):
            try:
                restore_backup(uid,key,uploaded.getvalue())
                audit(uid,"backup_restored","Backup restored")
                st.success("Backup restored."); st.rerun()
            except Exception as e: st.error(f"Restore failed: {e}")

def sign_export_page(uid, key):
    st.header("Sign & export documents")
    projects = list_projects(uid)
    if not projects:
        st.info("Create a project before exporting a signed document.")
        return
    selected = st.selectbox("Project", projects, format_func=lambda p: f'{p["code"]} — {p["title"]}')
    desc = decrypt_bytes(key, selected["description"]).decode() if selected["description"] else ""
    notes = decrypt_bytes(key, selected["notes"]).decode() if selected["notes"] else ""
    photos = list_photo_records(uid, selected["id"])
    include_notes = st.checkbox("Include confidential notes", value=False)
    include_photos = st.checkbox("Include encrypted photographs", value=True)
    watermark = st.checkbox("Add Fraximus logo watermark", value=True)
    signer = st.text_input("Signatory name")
    designation = st.text_input("Designation")
    st.caption("Draw your signature below on a touchscreen, mouse or trackpad. Signature capture is an electronic handwritten signature, not a certified digital signature.")
    signature_png = None
    try:
        from streamlit_drawable_canvas import st_canvas
        canvas = st_canvas(stroke_width=3, stroke_color="#071A36", background_color="#FFFFFF",
                           height=160, width=520, drawing_mode="freedraw", key="fraximus_signature")
        if canvas.image_data is not None:
            from PIL import Image
            import numpy as np
            arr = canvas.image_data.astype("uint8")
            if arr[:,:,:3].max() > 0:
                b = io.BytesIO()
                Image.fromarray(arr).save(b, format="PNG")
                signature_png = b.getvalue()
    except Exception:
        st.warning("Signature canvas is unavailable. Install streamlit-drawable-canvas or upload a signature PNG.")
    uploaded_sig = st.file_uploader("Or upload signature image (PNG)", type=["png"])
    if uploaded_sig:
        signature_png = uploaded_sig.getvalue()
    if st.button("Generate signed PDF"):
        if not signer.strip() or not signature_png:
            st.error("Enter the signatory name and provide a signature.")
            return
        from signatures import normalize_signature_png
        from datetime import datetime, timezone
        from security import sha256_bytes
        try:
            signature_png = normalize_signature_png(signature_png)
            story, styles = base_story(f"Signed Project Report — {selected['code']}")
            story.append(__import__("reportlab.platypus",fromlist=["Paragraph"]).Paragraph(selected["title"],styles["FraxiHead"]))
            story.append(__import__("reportlab.platypus",fromlist=["Paragraph"]).Paragraph(f"Category: {selected['category']} | Priority: {selected['priority']} | Status: {selected['status']}",styles["Normal"]))
            story.append(__import__("reportlab.platypus",fromlist=["Paragraph"]).Paragraph("Project description",styles["FraxiHead"]))
            story.append(__import__("reportlab.platypus",fromlist=["Paragraph"]).Paragraph(desc.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;") or "No description supplied.",styles["BodyText"]))
            if include_notes and notes:
                story.append(__import__("reportlab.platypus",fromlist=["Paragraph"]).Paragraph("Confidential notes",styles["FraxiHead"]))
                story.append(__import__("reportlab.platypus",fromlist=["Paragraph"]).Paragraph(notes.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;"),styles["BodyText"]))
            if include_photos and photos:
                from documents import add_photos
                story.append(__import__("reportlab.platypus",fromlist=["Paragraph"]).Paragraph("Photographs",styles["FraxiHead"]))
                add_photos(story,photos,key,styles)
            signed_at=datetime.now(timezone.utc).isoformat(timespec="seconds")
            add_signature_block(story,styles,signature_png,signer.strip(),designation.strip(),signed_at)
            pdf=make_pdf(story,watermark)
            digest=sha256_bytes(pdf)
            story2, styles2 = base_story(f"Signed Project Report — {selected['code']}")
            story2.append(__import__("reportlab.platypus",fromlist=["Paragraph"]).Paragraph(selected["title"],styles2["FraxiHead"]))
            story2.append(__import__("reportlab.platypus",fromlist=["Paragraph"]).Paragraph(desc.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;") or "No description supplied.",styles2["BodyText"]))
            if include_notes and notes:
                story2.append(__import__("reportlab.platypus",fromlist=["Paragraph"]).Paragraph(notes.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;"),styles2["BodyText"]))
            if include_photos and photos:
                from documents import add_photos
                add_photos(story2,photos,key,styles2)
            add_signature_block(story2,styles2,signature_png,signer.strip(),designation.strip(),signed_at,digest)
            final_pdf=make_pdf(story2,watermark)
            digest=sha256_bytes(final_pdf)
            st.success(f"Signed PDF generated. SHA-256: {digest}")
            st.download_button("Download signed PDF",final_pdf,file_name=f'{selected["code"]}_SIGNED_Fraximus.pdf',mime="application/pdf")
            audit(uid,"signed_pdf_generated",f'{selected["code"]}; signer={signer}; sha256={digest}')
        except Exception as exc:
            st.error(f"Could not generate signed PDF: {exc}")


if __name__ == "__main__":
    main()
