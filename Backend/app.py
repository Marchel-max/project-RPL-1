import json
import datetime
import os
import certifi
from datetime import datetime
from pathlib import Path
from flask import Flask, flash, redirect, render_template, request, session, url_for
import mysql.connector
from dotenv import load_dotenv

# Wajib tambahkan baris ini untuk enkripsi password:
from werkzeug.security import generate_password_hash, check_password_hash

# Konfigurasi Path Folder Frontend
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "Frontend"
load_dotenv(BASE_DIR / ".env")

app = Flask(__name__, template_folder=str(FRONTEND_DIR), static_folder=str(FRONTEND_DIR))
app.secret_key = os.getenv("SECRET_KEY")
if not app.secret_key:
    if os.getenv("RENDER"):
        raise RuntimeError("SECRET_KEY must be configured in the Render environment.")
    app.secret_key = "local-development-only-change-me"

# Konfigurasi Koneksi Database MySQL
db_config = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "autoservis")
}
mysql_ssl_ca = os.getenv("MYSQL_SSL_CA")
if mysql_ssl_ca or os.getenv("VERCEL"):
    db_config.update({
        "ssl_ca": mysql_ssl_ca or certifi.where(),
        "ssl_verify_cert": True,
        "ssl_verify_identity": True
    })

def get_db_connection():
    return mysql.connector.connect(**db_config)

def ensure_inventory_history_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS inventory_history (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                inventory_id INT NULL,
                item_name VARCHAR(150) NOT NULL,
                action_type VARCHAR(30) NOT NULL,
                stock_before INT NULL,
                stock_after INT NULL,
                details TEXT NULL,
                actor_user_id INT NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_inventory_history_user_date (user_id, created_at),
                INDEX idx_inventory_history_item (user_id, inventory_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
    finally:
        cursor.close()
        conn.close()

def record_inventory_history(
    cursor, user_id, inventory_id, item_name, action_type,
    stock_before, stock_after, details, actor_user_id
):
    cursor.execute("""
        INSERT INTO inventory_history
            (user_id, inventory_id, item_name, action_type, stock_before, stock_after, details, actor_user_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        user_id, inventory_id, item_name, action_type, stock_before,
        stock_after, details, actor_user_id
    ))

# Helper Pengecekan Limit Freemium
def check_free_limit(user_id, feature_type):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT plan_type FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    
    if not user or user.get('plan_type') == 'pro':
        cursor.close()
        conn.close()
        return True, "Akses Pro"
        
    if feature_type == 'add_item':
        cursor.execute("SELECT COUNT(*) AS total FROM inventory WHERE user_id = %s", (user_id,))
        if cursor.fetchone()['total'] >= 100:
            cursor.close()
            conn.close()
            return False, "Batas maksimal 100 jenis barang untuk akun Gratis telah tercapai!"
            
    elif feature_type == 'checkout':
        cursor.execute("""
            SELECT COUNT(*) AS total FROM transactions 
            WHERE user_id = %s AND DATE(created_at) = CURRENT_DATE()
        """, (user_id,))
        if cursor.fetchone()['total'] >= 50:
            cursor.close()
            conn.close()
            return False, "Batas maksimal 50 transaksi harian untuk akun Gratis telah tercapai!"
            
    cursor.close()
    conn.close()
    return True, "OK"

# -------------------------------
# ROUTE AUTH & NAVIGASI
# -------------------------------

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["nama_toko"] = user["nama_toko"]
            session["plan_type"] = user["plan_type"]
            return redirect(url_for("dashboard"))

        flash("Email atau password salah. Silakan coba lagi.")

    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        nama_toko = request.form.get("nama_toko")
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        hashed_pw = generate_password_hash(password)

        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (nama_toko, email, password_hash) VALUES (%s, %s, %s)",
                (nama_toko, email, hashed_pw)
            )
            conn.commit()
            cursor.close()
            conn.close()

            flash("Pendaftaran berhasil! Silakan login.")
            return redirect(url_for("login"))
        except mysql.connector.Error:
            flash("Email sudah terdaftar atau terjadi kesalahan.")

    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/health")
def health():
    return {"status": "ok"}, 200

# -------------------------------
# ROUTE INVENTARIS / DASHBOARD
# -------------------------------

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    user_id = session["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM inventory WHERE user_id = %s ORDER BY id DESC", (user_id,))
    items = cursor.fetchall()

    cursor.execute("""
        SELECT 
            COUNT(*) as total_item,
            SUM(CASE WHEN tipe = 'barang' THEN 1 ELSE 0 END) as total_barang,
            SUM(CASE WHEN tipe = 'layanan' THEN 1 ELSE 0 END) as total_layanan,
            SUM(CASE WHEN tipe = 'barang' AND stok <= stok_minimal THEN 1 ELSE 0 END) as stok_kritis
        FROM inventory WHERE user_id = %s
    """, (user_id,))
    summary = cursor.fetchone()

    cursor.close()
    conn.close()

    return render_template("index.html", items=items, summary=summary)

@app.route("/tambah_inventory", methods=["POST"])
def tambah_inventory():
    if "user_id" not in session:
        return redirect(url_for("login"))
        
    user_id = session["user_id"]
    
    is_allowed, msg = check_free_limit(user_id, 'add_item')
    if not is_allowed:
        flash(msg)
        return redirect(url_for("dashboard"))

    kode_barang = request.form.get("kode_barang")
    nama_barang = request.form.get("nama_barang")
    tipe = request.form.get("tipe", "barang")
    harga_jual = float(request.form.get("harga_jual", 0))
    harga_beli = float(request.form.get("harga_beli", 0))
    stok = int(request.form.get("stok", 0))

    if tipe == "layanan":
        stok = 9999
        harga_beli = 0
    elif stok < 0:
        flash("Stok awal tidak boleh kurang dari nol.")
        return redirect(url_for("dashboard"))

    ensure_inventory_history_table()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO inventory (user_id, kode_barang, nama_barang, tipe, stok, harga_beli, harga_jual)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, (user_id, kode_barang, nama_barang, tipe, stok, harga_beli, harga_jual))
    inventory_id = cursor.lastrowid
    record_inventory_history(
        cursor, user_id, inventory_id, nama_barang,
        "barang_masuk" if tipe == "barang" and stok > 0 else "barang_dibuat",
        0 if tipe == "barang" and stok > 0 else None,
        stok if tipe == "barang" else None,
        "Stok awal: {} unit".format(stok) if tipe == "barang" else "Item baru ditambahkan",
        user_id
    )

    conn.commit()
    cursor.close()
    conn.close()
    
    return redirect(url_for("dashboard"))

@app.route("/edit/<int:id>", methods=["POST"])
def edit_item(id):
    if "user_id" not in session:
        return redirect(url_for("login"))
        
    user_id = session["user_id"]
    kode_barang = request.form["kode_barang"]
    nama_barang = request.form["nama_barang"]
    tipe = request.form.get("tipe", "barang")
    if tipe not in ("barang", "layanan"):
        flash("Tipe item tidak valid.")
        return redirect(url_for("dashboard"))

    stok = 9999 if tipe == "layanan" else int(request.form.get("stok", 0))
    harga_beli = 0 if tipe == "layanan" else float(request.form.get("harga_beli", 0))
    harga_jual = float(request.form.get("harga_jual", 0))
    if stok < 0:
        flash("Stok tidak boleh kurang dari nol.")
        return redirect(url_for("dashboard"))

    ensure_inventory_history_table()
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT * FROM inventory WHERE id = %s AND user_id = %s FOR UPDATE",
        (id, user_id)
    )
    current = cursor.fetchone()
    if not current:
        cursor.close()
        conn.close()
        flash("Item tidak ditemukan.")
        return redirect(url_for("dashboard"))

    fields = {
        "Kode barang": (current["kode_barang"], kode_barang),
        "Nama barang": (current["nama_barang"], nama_barang),
        "Tipe": (current["tipe"], tipe),
        "Stok": (current["stok"], stok),
        "Harga beli": (float(current["harga_beli"]), harga_beli),
        "Harga jual": (float(current["harga_jual"]), harga_jual)
    }
    changes = {
        label: {"sebelum": before, "sesudah": after}
        for label, (before, after) in fields.items()
        if before != after
    }

    cursor.execute("""
        UPDATE inventory 
        SET kode_barang=%s, nama_barang=%s, tipe=%s, stok=%s, harga_beli=%s, harga_jual=%s
        WHERE id=%s AND user_id=%s
    """, (kode_barang, nama_barang, tipe, stok, harga_beli, harga_jual, id, user_id))
    stock_adjusted = current["tipe"] == "barang" and tipe == "barang" and current["stok"] != stok
    if changes:
        record_inventory_history(
            cursor, user_id, id, nama_barang,
            "penyesuaian" if stock_adjusted else "perubahan_data",
            current["stok"] if stock_adjusted else None,
            stok if stock_adjusted else None,
            json.dumps(changes, ensure_ascii=False),
            user_id
        )

    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for("dashboard"))

@app.route("/delete/<int:id>")
def delete_item(id):
    if "user_id" not in session:
        return redirect(url_for("login"))
        
    user_id = session["user_id"]
    ensure_inventory_history_table()
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT nama_barang, tipe, stok FROM inventory WHERE id = %s AND user_id = %s FOR UPDATE",
        (id, user_id)
    )
    item = cursor.fetchone()
    if item:
        record_inventory_history(
            cursor, user_id, id, item["nama_barang"], "barang_dihapus",
            item["stok"] if item["tipe"] == "barang" else None, None,
            "Item dihapus dari inventaris", user_id
        )
    cursor.execute("DELETE FROM inventory WHERE id = %s AND user_id = %s", (id, user_id))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for("dashboard"))

@app.route("/riwayat_stok", methods=["GET", "POST"])
def riwayat_stok():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]
    ensure_inventory_history_table()
    if request.method == "POST":
        try:
            inventory_id = int(request.form.get("inventory_id", ""))
            jumlah = int(request.form.get("jumlah", ""))
        except ValueError:
            flash("Pilih barang dan masukkan jumlah yang valid.")
            return redirect(url_for("riwayat_stok"))

        arah = request.form.get("arah")
        keterangan = (request.form.get("keterangan") or "").strip()
        if jumlah <= 0 or arah not in ("masuk", "keluar") or len(keterangan) > 500:
            flash("Jumlah, jenis perubahan, atau panjang keterangan tidak valid.")
            return redirect(url_for("riwayat_stok"))

        perubahan = jumlah if arah == "masuk" else -jumlah
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT id, nama_barang, tipe, stok FROM inventory
            WHERE id = %s AND user_id = %s FOR UPDATE
        """, (inventory_id, user_id))
        item = cursor.fetchone()
        if not item or item["tipe"] != "barang":
            conn.rollback()
            cursor.close()
            conn.close()
            flash("Barang fisik tidak ditemukan.")
            return redirect(url_for("riwayat_stok"))

        stok_baru = item["stok"] + perubahan
        if stok_baru < 0:
            conn.rollback()
            cursor.close()
            conn.close()
            flash("Stok tidak cukup untuk pengurangan tersebut.")
            return redirect(url_for("riwayat_stok"))

        cursor.execute(
            "UPDATE inventory SET stok = %s WHERE id = %s AND user_id = %s",
            (stok_baru, inventory_id, user_id)
        )
        details = keterangan or (
            "Penambahan stok manual" if arah == "masuk" else "Pengurangan stok manual"
        )
        record_inventory_history(
            cursor, user_id, inventory_id, item["nama_barang"],
            "barang_masuk" if arah == "masuk" else "penyesuaian",
            item["stok"], stok_baru, details, user_id
        )
        conn.commit()
        cursor.close()
        conn.close()
        flash("Perubahan stok berhasil dicatat.")
        return redirect(url_for("riwayat_stok", inventory_id=inventory_id))

    inventory_filter = request.args.get("inventory_id", "").strip()
    tanggal_mulai = request.args.get("tanggal_mulai", "").strip()
    tanggal_selesai = request.args.get("tanggal_selesai", "").strip()
    try:
        if inventory_filter:
            inventory_filter = str(int(inventory_filter))
        tanggal_mulai_obj = datetime.strptime(tanggal_mulai, "%Y-%m-%d") if tanggal_mulai else None
        tanggal_selesai_obj = datetime.strptime(tanggal_selesai, "%Y-%m-%d") if tanggal_selesai else None
        if tanggal_mulai_obj and tanggal_selesai_obj and tanggal_mulai_obj > tanggal_selesai_obj:
            raise ValueError
    except ValueError:
        flash("Filter tanggal atau barang tidak valid.")
        return redirect(url_for("riwayat_stok"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT id, nama_barang, stok FROM inventory WHERE user_id = %s AND tipe = 'barang' ORDER BY nama_barang",
        (user_id,)
    )
    items = cursor.fetchall()

    conditions = ["user_id = %s"]
    params = [user_id]
    if inventory_filter:
        conditions.append("inventory_id = %s")
        params.append(inventory_filter)
    if tanggal_mulai:
        conditions.append("created_at >= %s")
        params.append(tanggal_mulai + " 00:00:00")
    if tanggal_selesai:
        conditions.append("created_at < DATE_ADD(%s, INTERVAL 1 DAY)")
        params.append(tanggal_selesai)
    cursor.execute("""
        SELECT id, inventory_id, item_name, action_type, stock_before, stock_after,
            details, actor_user_id, created_at
        FROM inventory_history
        WHERE {}
        ORDER BY created_at DESC, id DESC
        LIMIT 500
    """.format(" AND ".join(conditions)), params)
    history = cursor.fetchall()
    cursor.close()
    conn.close()

    action_labels = {
        "barang_masuk": "Barang masuk",
        "barang_keluar": "Barang keluar (penjualan)",
        "penyesuaian": "Penyesuaian stok",
        "perubahan_data": "Perubahan data",
        "barang_dibuat": "Barang ditambahkan",
        "barang_dihapus": "Barang dihapus"
    }
    for event in history:
        event["action_label"] = action_labels.get(event["action_type"], event["action_type"])
        if event["action_type"] == "perubahan_data":
            changes = json.loads(event["details"] or "{}")
            event["details"] = "; ".join(
                "{}: {} menjadi {}".format(label, change["sebelum"], change["sesudah"])
                for label, change in changes.items()
            )

    return render_template(
        "riwayat_stok.html",
        items=items,
        history=history,
        inventory_filter=inventory_filter,
        tanggal_mulai=tanggal_mulai,
        tanggal_selesai=tanggal_selesai
    )

# -------------------------------
# ROUTE POS KASIR & TRANSAKSI
# -------------------------------

@app.route("/kasir")
def kasir():
    if "user_id" not in session:
        return redirect(url_for("login"))
        
    user_id = session["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM inventory WHERE user_id = %s AND stok > 0", (user_id,))
    items = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template("kasir.html", items=items)

@app.route("/proses_transaksi", methods=["POST"])
def proses_transaksi():
    if "user_id" not in session:
        return redirect(url_for("login"))
        
    user_id = session["user_id"]
    
    is_allowed, msg = check_free_limit(user_id, 'checkout')
    if not is_allowed:
        flash(msg)
        return redirect(url_for("kasir"))

    nama_pelanggan = request.form.get("nama_pelanggan", "Umum")
    inventory_ids = request.form.getlist("inventory_id[]")
    jumlah_list = request.form.getlist("jumlah[]")
    harga_list = request.form.getlist("harga_satuan[]")

    no_nota_otomatis = "INV-" + datetime.now().strftime("%Y%m%d%H%M%S")

    ensure_inventory_history_table()
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        INSERT INTO transactions (user_id, no_nota, nama_pelanggan, total_harga) 
        VALUES (%s, %s, %s, %s)
    """, (user_id, no_nota_otomatis, nama_pelanggan, 0))
    transaction_id = cursor.lastrowid
    
    total_bayar = 0
    for i in range(len(inventory_ids)):
        inv_id = inventory_ids[i]
        jumlah_beli = int(jumlah_list[i]) if i < len(jumlah_list) else 1
        harga_satuan = float(harga_list[i]) if i < len(harga_list) else 0
        if jumlah_beli <= 0:
            conn.rollback()
            cursor.close()
            conn.close()
            flash("Jumlah item harus lebih dari nol.")
            return redirect(url_for("kasir"))
        
        subtotal = jumlah_beli * harga_satuan
        total_bayar += subtotal
        
        cursor.execute(
            "SELECT tipe, nama_barang, stok FROM inventory WHERE id = %s AND user_id = %s FOR UPDATE",
            (inv_id, user_id)
        )
        barang = cursor.fetchone()
        if not barang:
            conn.rollback()
            cursor.close()
            conn.close()
            flash("Salah satu item tidak ditemukan.")
            return redirect(url_for("kasir"))

        if barang["tipe"] == "barang" and barang["stok"] < jumlah_beli:
            conn.rollback()
            cursor.close()
            conn.close()
            flash("Stok {} tidak mencukupi.".format(barang["nama_barang"]))
            return redirect(url_for("kasir"))
        
        cursor.execute("""
            INSERT INTO transaction_details (transaction_id, inventory_id, jumlah, harga_satuan, subtotal)
            VALUES (%s, %s, %s, %s, %s)
        """, (transaction_id, inv_id, jumlah_beli, harga_satuan, subtotal))
        
        if barang and barang.get('tipe') == 'barang':
            cursor.execute("""
                UPDATE inventory SET stok = stok - %s WHERE id = %s AND user_id = %s
            """, (jumlah_beli, inv_id, user_id))
            record_inventory_history(
                cursor, user_id, inv_id, barang["nama_barang"], "barang_keluar",
                barang["stok"], barang["stok"] - jumlah_beli,
                "Penjualan {}".format(no_nota_otomatis), user_id
            )
            
    cursor.execute("UPDATE transactions SET total_harga = %s WHERE id = %s AND user_id = %s", (total_bayar, transaction_id, user_id))
    
    conn.commit()
    cursor.close()
    conn.close()
    
    return redirect(url_for("laporan"))

@app.route("/laporan")
def laporan():
    if "user_id" not in session:
        return redirect(url_for("login"))
        
    user_id = session["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT COUNT(id) AS total_transaksi, IFNULL(SUM(total_harga), 0) AS total_omzet
        FROM transactions WHERE user_id = %s
    """, (user_id,))
    summary = cursor.fetchone()
    
    cursor.execute("""
        SELECT t.id, t.no_nota, t.nama_pelanggan, t.total_harga, t.created_at AS tanggal_transaksi,
            JSON_ARRAYAGG(
                JSON_OBJECT(
                    'nama_barang', COALESCE(i.nama_barang, 'Barang Dihapus'),
                    'jumlah', td.jumlah, 'harga_satuan', td.harga_satuan, 'subtotal', td.subtotal
                )
            ) AS items_json
        FROM transactions t
        LEFT JOIN transaction_details td ON t.id = td.transaction_id
        LEFT JOIN inventory i ON td.inventory_id = i.id
        WHERE t.user_id = %s GROUP BY t.id ORDER BY t.id DESC
    """, (user_id,))
    transaksi_raw = cursor.fetchall()
    
    transaksi_list = []
    for row in transaksi_raw:
        raw_json = row.get('items_json')
        if isinstance(raw_json, str):
            try:
                row['detail_items'] = json.loads(raw_json)
            except:
                row['detail_items'] = []
        elif isinstance(raw_json, list):
            row['detail_items'] = raw_json
        else:
            row['detail_items'] = []
        transaksi_list.append(row)

    cursor.close()
    conn.close()
    return render_template("laporan.html", summary=summary, transaksi=transaksi_list)

if __name__ == "__main__":
    app.run(
        debug=os.getenv("FLASK_DEBUG", "").lower() == "true",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000"))
    )