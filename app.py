import hashlib
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Util.Padding import pad, unpad
from PIL import Image, ImageDraw, ImageFont # Pastikan ImageDraw dan ImageFont ada
from PIL.PngImagePlugin import PngInfo
import base64
import json
import os
import functools
import re
import qrcode
from io import BytesIO
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    send_from_directory,
)
from werkzeug.utils import secure_filename

# --- Konfigurasi Flask ---
app = Flask(__name__)
app.secret_key = "ganti-ini-dengan-kunci-rahasia-yang-sangat-aman"
app.config["UPLOAD_FOLDER"] = "uploads"
app.config["GENERATED_FOLDER"] = "generated"

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(app.config["GENERATED_FOLDER"], exist_ok=True)

# =====================================================================
# FUNGSI HELPER (Kriptografi, Hash, JSON, dll.)
# =====================================================================

# (SEMUA FUNGSI HELPER LAMA ANDA TETAP SAMA)
# (hash_data, save_key, load_key, caesar_cipher_encrypt, rc4_encrypt, 
#  aes_encrypt, aes_decrypt, steganography_encrypt, steganography_decrypt, 
#  save_member_data, load_member_data, decrypt_member_name_from_key, 
#  decrypt_all_members)
def hash_data(data):
    return hashlib.sha256(data.encode()).hexdigest()

def save_key(key, filename="key.bin"):
    with open(filename, "wb") as file:
        file.write(key)

def load_key(filename="key.bin"):
    if os.path.exists(filename):
        with open(filename, "rb") as file:
            return file.read()
    return None

def caesar_cipher_encrypt(text, shift):
    encrypted_text = ""
    for char in text:
        if char.isalpha():
            shift_base = 65 if char.isupper() else 97
            encrypted_text += chr((ord(char) - shift_base + shift) % 26 + shift_base)
        else:
            encrypted_text += char
    return encrypted_text

def rc4_encrypt(key, text):
    S = list(range(256))
    j = 0
    out = []
    for i in range(256):
        j = (j + S[i] + ord(key[i % len(key)])) % 256
        S[i], S[j] = S[j], S[i]
    i = j = 0
    for char in text:
        i = (i + 1) % 256
        j = (j + S[i]) % 256
        S[i], S[j] = S[j], S[i]
        K = S[(S[i] + S[j]) % 256]
        out.append(chr(ord(char) ^ K))
    return "".join(out)

def aes_encrypt(key, data):
    cipher = AES.new(key, AES.MODE_CBC)
    ciphertext = cipher.encrypt(pad(data.encode(), AES.block_size))
    return cipher.iv + ciphertext

def aes_decrypt(key, ciphertext):
    iv = ciphertext[: AES.block_size]
    cipher = AES.new(key, AES.MODE_CBC, iv)
    return unpad(cipher.decrypt(ciphertext[AES.block_size :]), AES.block_size).decode()

def steganography_encrypt(image_path, message, output_path):
    try:
        img = Image.open(image_path)
        metadata = PngInfo()
        metadata.add_text("message", message) 
        img.save(output_path, "PNG", pnginfo=metadata)
        return True
    except Exception as e:
        print(f"Error steganography_encrypt: {e}")
        return False

def steganography_decrypt(image_path):
    try:
        img = Image.open(image_path)
        message = img.text.get("message")
        if message:
            return message
        return None
    except Exception as e:
        print(f"Error steganography_decrypt: {e}")
        return None

def save_member_data(data, filename="members.json"):
    with open(filename, "w") as file:
        json.dump(data, file, indent=4)

def load_member_data(filename="members.json"):
    if os.path.exists(filename):
        try:
            with open(filename, "r") as file:
                return json.load(file)
        except json.JSONDecodeError:
            return {}
    return {}

def decrypt_member_name_from_key(encrypted_name_hex, aes_key):
    try:
        encrypted_name = bytes.fromhex(encrypted_name_hex)
        aes_decrypted = aes_decrypt(aes_key, encrypted_name)
        rc4_decrypted = rc4_encrypt("mysecretkey", aes_decrypted)
        return caesar_cipher_encrypt(rc4_decrypted, -3)
    except Exception:
        return None

def decrypt_all_members(data, aes_key):
    decrypted_members = []
    for encrypted_name_hex, details in data.items():
        try:
            name = decrypt_member_name_from_key(encrypted_name_hex, aes_key)
            if not name:
                continue
            encrypted_data = bytes.fromhex(details["encrypted_data"])
            aes_decrypted = aes_decrypt(aes_key, encrypted_data)
            rc4_decrypted = rc4_encrypt("mysecretkey", aes_decrypted)
            caesar_decrypted = caesar_cipher_encrypt(rc4_decrypted, -3)
            age, telepon = caesar_decrypted.split("|")
            
            decrypted_members.append({
                "name_hex": encrypted_name_hex,
                "name": name,
                "age": age,
                "telepon": telepon,
                "points": details.get("total_poin", 0)
            })
        except Exception as e:
            print(f"Kesalahan saat mendekripsi member: {e}")
    return decrypted_members


# *** FUNGSI INI DIPERBARUI TOTAL ***
# *** (Meniru Desain Struk Thermal Printer dari HTML) ***
def generate_simple_receipt_image(order_details):
    try:
        # Mencoba memuat font monospace (seperti di kasir)
        # Pastikan font 'cour.ttf' (Courier New) ada di Windows
        # atau ganti dengan font lain jika di Mac/Linux
        font_reg = ImageFont.truetype("cour.ttf", 18)
        font_bold = ImageFont.truetype("courbd.ttf", 18)
        font_header = ImageFont.truetype("courbd.ttf", 24)
    except IOError:
        # Fallback jika font tidak ditemukan
        print("Warning: Font Courier New (cour.ttf) tidak ditemukan, pakai font default.")
        font_reg = ImageFont.load_default()
        font_bold = ImageFont.load_default()
        font_header = ImageFont.load_default()
        
    img_width = 360 # Menyamai max-width HTML
    padding = 20
    line_height = 25 # Jarak antar baris
    img_height = 450 # Tinggi kertas struk (bisa disesuaikan)
    
    img = Image.new('RGB', (img_width, img_height), 'white')
    draw = ImageDraw.Draw(img)
    
    current_y = padding
    # Garis pemisah (meniru `dashed` dengan teks)
    line_text = "------------------------------" 
    
    # 1. Header (cocokkan dengan HTML)
    draw.text((img_width / 2, current_y), "Kopi Kripto", font=font_header, fill='black', anchor='mt')
    current_y += line_height * 1.2
    draw.text((img_width / 2, current_y), "Jl. Jenderal Sudirman No. 123", font=font_reg, fill='black', anchor='mt')
    current_y += line_height
    draw.text((img_width / 2, current_y), "Telp: (021) 555-1234", font=font_reg, fill='black', anchor='mt')
    current_y += line_height
    draw.text((img_width / 2, current_y), line_text, font=font_reg, fill='black', anchor='mt')
    current_y += line_height * 2

    # 2. Info Pelanggan
    draw.text((img_width / 2, current_y), "Pesanan Non-Member", font=font_bold, fill='black', anchor='mt')
    current_y += line_height * 2

    # 3. Detail Pesanan (cocokkan dengan HTML)
    item_text = order_details['item']
    # Format harga satuan
    price_text = f"Rp {order_details['unit_price']:,}"
    draw.text((padding, current_y), item_text, font=font_reg, fill='black')
    draw.text((img_width - padding, current_y), price_text, font=font_reg, fill='black', anchor='rt') # Rata kanan
    current_y += line_height

    qty_text = f"(Jumlah: x {order_details['quantity']})"
    draw.text((padding, current_y), qty_text, font=font_reg, fill='black')
    current_y += line_height * 1.5

    # 4. Total Section (cocokkan dengan HTML)
    draw.text((padding, current_y), line_text, font=font_reg, fill='black')
    current_y += line_height

    total_label = "Total Bayar:"
    # Format total
    total_value = f"Rp {order_details['total']:,}"
    draw.text((padding, current_y), total_label, font=font_bold, fill='black')
    draw.text((img_width - padding, current_y), total_value, font=font_bold, fill='black', anchor='rt') # Rata kanan
    current_y += line_height

    draw.text((padding, current_y), line_text, font=font_reg, fill='black')
    current_y += line_height * 2

    # 5. Footer (cocokkan dengan HTML)
    draw.text((img_width / 2, current_y), "-- Terima Kasih --", font=font_reg, fill='black', anchor='mt')

    # 6. Simpan file
    filename = f"struk_nonmember_{get_random_bytes(4).hex()}.png"
    output_path = os.path.join(app.config["GENERATED_FOLDER"], filename)
    img.save(output_path)
    return filename
# *** AKHIR FUNGSI YANG DIPERBARUI ***


# =====================================================================
# PEMUATAN AWAL APLIKASI
# =====================================================================
# (TIDAK BERUBAH)
aes_key = load_key()
if aes_key is None:
    aes_key = get_random_bytes(16)
    save_key(aes_key)
member_data = load_member_data()

# =====================================================================
# DECORATOR (PENGECEK LOGIN)
# =====================================================================
# (TIDAK BERUBAH)
def admin_required(f):
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Anda harus login sebagai admin untuk mengakses halaman ini.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

def member_required(f):
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("role") != "member":
            flash("Anda harus login sebagai member untuk mengakses halaman ini.", "error")
            return redirect(url_for("member_login"))
        return f(*args, **kwargs)
    return decorated_function

# =====================================================================
# RUTE UTAMA (Gerbang, Login, Logout)
# =====================================================================
# (TIDAK BERUBAH)
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        if username == "admin" and password == "admin":
            session["logged_in"] = True
            session["role"] = "admin"
            session["username"] = "admin"
            flash("Login admin/kasir berhasil!", "success")
            return redirect(url_for("admin_dashboard"))
        flash("Login gagal! Username atau password salah.", "error")
        return redirect(url_for("login"))
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Anda telah berhasil logout.", "success")
    return redirect(url_for("index"))

# =====================================================================
# RUTE ADMIN & KASIR
# =====================================================================
# (Rute /admin/dashboard, /admin/add_member, /admin/view_members TIDAK BERUBAH)
@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    return render_template("admin_dashboard.html")

@app.route("/admin/add_member", methods=["GET", "POST"])
@admin_required
def add_member():
    if request.method == "POST":
        name = request.form["name"]
        age = request.form["age"]
        telepon = request.form["telepon"]
        password = request.form["password"]
        hashed_password = hash_data(password)
        raw_data = f"{age}|{telepon}"
        caesar_encrypted_data = caesar_cipher_encrypt(raw_data, 3)
        rc4_encrypted_data = rc4_encrypt("mysecretkey", caesar_encrypted_data)
        aes_encrypted_data = aes_encrypt(aes_key, rc4_encrypted_data)
        caesar_encrypted_name = caesar_cipher_encrypt(name, 3)
        rc4_encrypted_name = rc4_encrypt("mysecretkey", caesar_encrypted_name)
        aes_encrypted_name = aes_encrypt(aes_key, rc4_encrypted_name)
        global member_data
        member_data = load_member_data()
        member_data[aes_encrypted_name.hex()] = {
            "password": hashed_password,
            "encrypted_data": aes_encrypted_data.hex(),
            "total_poin": 0
        }
        save_member_data(member_data)
        flash("Member baru berhasil ditambahkan!", "success")
        return redirect(url_for("admin_dashboard"))
    return render_template("add_member.html") 

@app.route("/admin/view_members")
@admin_required
def view_members():
    global member_data
    member_data = load_member_data()
    decrypted_list = decrypt_all_members(member_data, aes_key)
    raw_data_list = []
    for key, value in member_data.items():
        raw_data_list.append({key: value})
    return render_template("view_members.html", members=decrypted_list, encrypted_data=raw_data_list)

# (Rute /admin/create_order TIDAK BERUBAH, karena logikanya sudah benar)
@app.route("/admin/create_order", methods=["GET", "POST"])
@admin_required
def create_order():
    global member_data
    member_data = load_member_data()
    members_list = decrypt_all_members(member_data, aes_key)

    if request.method == "POST":
        try:
            member_hex = request.form["member_hex"]
            item_name = request.form["item_name"]
            quantity = int(request.form["quantity"])
            unit_price = int(request.form["unit_price"])
            
            total_harga = quantity * unit_price
            
            if member_hex == "non_member":
                order_details = {
                    "item": item_name,
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "total": total_harga
                }
                
                # 1. Hasilkan gambar struk (sekarang dengan desain baru)
                receipt_filename = generate_simple_receipt_image(order_details)
                
                # 2. Render halaman baru
                return render_template("show_simple_receipt.html", 
                                       order=order_details, 
                                       filename=receipt_filename)
            
            else:
                # --- ALUR MEMBER (TIDAK BERUBAH) ---
                poin_didapat = (total_harga // 10000) * 3
                member_data = load_member_data()
                current_points = member_data[member_hex].get("total_poin", 0)
                poin_baru = current_points + poin_didapat
                member_data[member_hex]["total_poin"] = poin_baru
                save_member_data(member_data)
                member_info = next(m for m in members_list if m["name_hex"] == member_hex)
                member_name = member_info["name"]
                teks_rahasia = (
                    f"--- Struk Kopi Rahasia ---\n"
                    f"ID: {member_hex}\n"
                    f"Pelanggan: {member_name}\n"
                    f"Pesanan: {item_name} (x{quantity})\n"
                    f"Total: Rp {total_harga}\n"
                    f"---------------------------\n"
                    f"Poin Didapat: +{poin_didapat}\n"
                    f"Total Poin Anda: {poin_baru}"
                )
                teks_caesar = caesar_cipher_encrypt(teks_rahasia, 3)
                teks_aes = aes_encrypt(aes_key, teks_caesar)
                pesan_stegano = base64.b64encode(teks_aes).decode('utf-8')
                base_image_path = "template.png" 
                output_filename = f"struk_{member_hex}_{get_random_bytes(4).hex()}.png"
                output_path = os.path.join(app.config["GENERATED_FOLDER"], output_filename)
                if not steganography_encrypt(base_image_path, pesan_stegano, output_path):
                    raise Exception("Gagal membuat gambar steganografi. Pastikan 'template.png' ada.")
                return redirect(url_for('show_receipt', filename=output_filename))

        except Exception as e:
            flash(f"Terjadi error: {e}", "error")
            return redirect(url_for("create_order"))

    return render_template("create_order.html", members=members_list)

# (Rute /admin/show_receipt dan /download/<filename> TIDAK BERUBAH)
@app.route("/admin/show_receipt/<filename>")
@admin_required
def show_receipt(filename):
    receipt_url = url_for('download_file', filename=filename, _external=True)
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(receipt_url)
    qr.make(fit=True)
    img = qr.make_image(fill='black', back_color='white')
    buf = BytesIO()
    img.save(buf, format="PNG")
    qr_image_data = base64.b64encode(buf.getvalue()).decode('utf-8')
    return render_template("show_receipt.html", qr_image_data=qr_image_data, receipt_url=receipt_url)

@app.route("/download/<filename>")
def download_file(filename):
    return send_from_directory(app.config["GENERATED_FOLDER"], filename, as_attachment=True)

# =====================================================================
# RUTE MEMBER (Login & Dashboard)
# =====================================================================
# (SEMUA RUTE MEMBER TIDAK BERUBAH)

def parse_struk_for_id(plaintext):
    match = re.search(r"ID:\s*([0-9a-fA-F]+)", plaintext) 
    if match:
        return match.group(1).strip()
    return None

def parse_struk_for_name(plaintext):
    match = re.search(r"Pelanggan:\s*(.+)", plaintext)
    if match:
        return match.group(1).strip()
    return None

@app.route("/member_login", methods=["GET", "POST"])
def member_login():
    if request.method == "POST":
        if "image" not in request.files or "kode_kripto" not in request.form:
            flash("Harap upload struk dan masukkan Password.", "error")
            return redirect(url_for("member_login"))
        file = request.files["image"]
        kode_kripto = request.form["kode_kripto"]
        if file.filename == "" or kode_kripto == "":
            flash("Harap upload struk dan masukkan Password.", "error")
            return redirect(url_for("member_login"))
        try:
            filename = secure_filename(file.filename)
            input_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            file.save(input_path)
            pesan_stegano = steganography_decrypt(input_path)
            if not pesan_stegano:
                raise Exception("Struk tidak valid (bukan steganografi).")
            teks_aes = base64.b64decode(pesan_stegano)
            teks_caesar = aes_decrypt(aes_key, teks_aes)
            teks_rahasia = caesar_cipher_encrypt(teks_caesar, -3)
            member_hex_key = parse_struk_for_id(teks_rahasia)
            if not member_hex_key:
                raise Exception("Data ID pelanggan tidak ditemukan di struk. Struk Anda mungkin sudah kedaluwarsa.")
            global member_data
            member_data = load_member_data()
            if member_hex_key not in member_data:
                raise Exception("Akun member tidak terdaftar.")
            hashed_form_password = hash_data(kode_kripto)
            stored_hash = member_data[member_hex_key]["password"]
            if hashed_form_password == stored_hash:
                member_name = decrypt_member_name_from_key(member_hex_key, aes_key)
                if not member_name:
                    member_name = parse_struk_for_name(teks_rahasia) 
                session["logged_in"] = True
                session["role"] = "member"
                session["username"] = member_name
                session["name_hex"] = member_hex_key
                flash(f"Selamat datang kembali, {member_name}!", "success")
                return redirect(url_for("member_dashboard"))
            else:
                raise Exception("Password salah.")
        except Exception as e:
            flash(f"Login Gagal: {e}", "error")
            return redirect(url_for("member_login"))
        finally:
            if 'input_path' in locals() and os.path.exists(input_path):
                os.remove(input_path)
    return render_template("member_login.html")

@app.route("/member/dashboard")
@member_required
def member_dashboard():
    try:
        member_hex = session["name_hex"]
        global member_data
        member_data = load_member_data()
        member_info = member_data[member_hex]
        encrypted_data = bytes.fromhex(member_info["encrypted_data"])
        aes_decrypted = aes_decrypt(aes_key, encrypted_data)
        rc4_decrypted = rc4_encrypt("mysecretkey", aes_decrypted)
        caesar_decrypted = caesar_cipher_encrypt(rc4_decrypted, -3)
        age, telepon = caesar_decrypted.split("|")
        data = {
            "name": session["username"],
            "age": age,
            "telepon": telepon,
            "total_poin": member_info.get("total_poin", 0)
        }
        return render_template("member_dashboard.html", member=data)
    except Exception as e:
        flash(f"Gagal memuat dashboard: {e}", "error")
        return redirect(url_for("member_login"))

# =====================================================================
# MENJALANKAN APLIKASI
# =====================================================================

if __name__ == "__main__":
    app.run(debug=True)