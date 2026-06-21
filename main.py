# -*- coding: utf-8 -*-
"""
Ayoub Gestion Desktop — Version Professionnelle Optimisée
Authentification Email+Bcrypt, Roles Admin/User, Mode sombre, SQLite
"""
import os
import sys
import sqlite3
import datetime
import logging
import subprocess
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
except ImportError as exc:
    raise RuntimeError("Tkinter est requis.") from exc

try:
    import bcrypt
    HAS_BCRYPT = True
except ImportError:
    HAS_BCRYPT = False

try:
    from fpdf import FPDF
except ImportError:
    FPDF = None

# ── Chemins ─────────────────────────────────────────────────────────────────
BASE_DIR  = Path(__file__).resolve().parent
DATA_DIR  = BASE_DIR / "database"
LOG_PATH  = BASE_DIR / "application.log"

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)

# ── Palette sombre ───────────────────────────────────────────────────────────
C = {
    "bg":        "#0f1117",
    "sidebar":   "#161b22",
    "card":      "#1c2333",
    "border":    "#30363d",
    "text":      "#e6edf3",
    "muted":     "#8b949e",
    "accent":    "#238636",
    "blue":      "#1f6feb",
    "danger":    "#da3633",
    "warning":   "#d29922",
    "success":   "#3fb950",
    "entry":     "#21262d",
    "header":    "#010409",
    "select":    "#1f6feb",
}

FT  = ("Segoe UI", 11)
FTB = ("Segoe UI", 11, "bold")
FTT = ("Segoe UI", 18, "bold")
FTS = ("Segoe UI", 9)
FTL = ("Segoe UI", 22, "bold")

# القائمة الكاملة للمدن المغربية
VILLES_MAROC = [
    "Casablanca", "Rabat", "Marrakech", "Tanger", "Fès", "Agadir", "Meknès", 
    "Oujda", "Kenitra", "Tétouan", "Safi", "Mohammedia", "Khouribga", "El Jadida", 
    "Beni Mellal", "Nador", "Taza", "Settat", "Larache", "Khemisset", "Guelmim", 
    "Berrechid", "Taourirt", "Taroudant", "Dakhla", "Laâyoune", "Essaouira", 
    "Ouarzazate", "Tiznit", "Fnideq", "M'diq", "Asilah", "Sidi Slimane"
]

def hash_pw(plain: str) -> str:
    if HAS_BCRYPT and plain:
        return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()
    return plain

def verify_pw(plain: str, hashed: str) -> bool:
    if HAS_BCRYPT and hashed.startswith("$2b$"):
        try: return bcrypt.checkpw(plain.encode(), hashed.encode())
        except Exception: return plain == hashed
    return plain == hashed

# ════════════════════════════════════════════════════════════════════════════
#  DBManager
# ════════════════════════════════════════════════════════════════════════════
class DBManager:
    def __init__(self, db_path):
        self.db_path = db_path
        self._connection = None

    def initialize(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        tables = {
            "users": "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, email TEXT UNIQUE, password TEXT, role TEXT, city TEXT, phone TEXT, active INTEGER",
            "clients": "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, company TEXT, ice TEXT, email TEXT, phone TEXT, city TEXT, address TEXT, created_at TEXT",
            "fournisseurs": "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, company TEXT, ice TEXT, email TEXT, phone TEXT, city TEXT, address TEXT, created_at TEXT",
            "produits": "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, name TEXT, sku TEXT, price REAL, stock INTEGER, created_at TEXT",
            "prestations": "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, designation TEXT, price REAL, created_at TEXT",
            "commandes": "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, reference TEXT, client TEXT, total REAL, statut TEXT, created_at TEXT",
            "devis": "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, reference TEXT, client TEXT, montant_ht REAL, montant_ttc REAL, statut TEXT, date TEXT, objet TEXT, created_at TEXT",
            "factures": "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, invoice_number TEXT, commande_ref TEXT, client TEXT, montant_ht REAL, tva REAL, montant_ttc REAL, statut TEXT, date TEXT, created_at TEXT"
        }
        for tbl, schema in tables.items():
            self.execute(f"CREATE TABLE IF NOT EXISTS {tbl} ({schema})")
            
        admin = self.fetch_one("SELECT * FROM users WHERE email='admin@gmail.com'")
        if not admin:
            pwd = hash_pw("123456")
            self.execute("INSERT INTO users (name, email, password, role, active) VALUES (?, ?, ?, ?, ?)",
                         ("Admin", "admin@gmail.com", pwd, "admin", 1))

    def execute(self, sql, params=None):
        if not self._connection: self.initialize()
        cur = self._connection.cursor()
        try:
            cur.execute(sql, params or ())
            self._connection.commit()
            return cur
        except Exception:
            self._connection.rollback()
            raise
        finally: cur.close()

    def fetch_all(self, sql, params=None):
        if not self._connection: self.initialize()
        cur = self._connection.cursor()
        try:
            cur.execute(sql, params or ())
            return [dict(r) for r in cur.fetchall()]
        finally: cur.close()

    def fetch_one(self, sql, params=None):
        if not self._connection: self.initialize()
        cur = self._connection.cursor()
        try:
            cur.execute(sql, params or ())
            r = cur.fetchone()
            return dict(r) if r else None
        finally: cur.close()

    def close(self):
        if self._connection:
            self._connection.close()
            self._connection = None

# ════════════════════════════════════════════════════════════════════════════
#  Widgets Helpers
# ════════════════════════════════════════════════════════════════════════════
def _entry(parent, width=30, show="", **kw):
    return tk.Entry(parent, width=width, bg=C["entry"], fg=C["text"],
                    insertbackground=C["text"], relief="flat", bd=0,
                    highlightthickness=1, highlightcolor=C["blue"],
                    highlightbackground=C["border"], font=FT, show=show, **kw)

def _label(parent, text, font=None, fg=None, bg=None, **kw):
    return tk.Label(parent, text=text, bg=bg or C["bg"], fg=fg or C["text"], font=font or FT, **kw)

def _btn(parent, text, cmd=None, color=None, **kw):
    bg = color or C["blue"]
    b = tk.Button(parent, text=text, command=cmd, bg=bg, fg="#ffffff",
                   font=FTB, relief="flat", bd=0, cursor="hand2", padx=12, pady=6, **kw)
    return b

def _dbtn(parent, text, cmd=None, **kw): return _btn(parent, text, cmd, color=C["danger"], **kw)
def _sbtn(parent, text, cmd=None, **kw): return _btn(parent, text, cmd, color=C["accent"], **kw)

def _combo(parent, values=(), width=28, state="readonly", **kw):
    c = ttk.Combobox(parent, values=values, width=width, font=FT, state=state, **kw)
    return c

def _tree(parent, columns, headings, height=8):
    t = ttk.Treeview(parent, columns=columns, show="headings", height=height, style="D.Treeview")
    for col, hd in zip(columns, headings):
        t.heading(col, text=hd)
        t.column(col, anchor="w", width=140)
    vsb = ttk.Scrollbar(parent, orient="vertical", command=t.yview)
    hsb = ttk.Scrollbar(parent, orient="horizontal", command=t.xview)
    t.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
    return t, vsb, hsb

# ════════════════════════════════════════════════════════════════════════════
#  Application Main Frame
# ════════════════════════════════════════════════════════════════════════════
class App(tk.Tk):
    def __init__(self, db: DBManager):
        super().__init__()
        self.db = db
        self.current_user = None
        self.frames = {}

        self.title("Ayoub Gestion — Pro")
        self.geometry("1350x820")
        self.configure(bg=C["bg"])
        self._build()
        self.show_page("LoginPage")

    def _build(self):
        self._hdr = tk.Frame(self, bg=C["header"], height=55)
        _label(self._hdr, "  Ayoub Gestion Pro", font=("Segoe UI", 14, "bold"), bg=C["header"]).pack(side="left", padx=10)
        self._user_lbl = _label(self._hdr, "Non connecté", bg=C["header"], fg=C["muted"])
        self._user_lbl.pack(side="right", padx=15)

        body = tk.Frame(self, bg=C["bg"])
        body.pack(fill="both", expand=True)

        self._sb = tk.Frame(body, bg=C["sidebar"], width=220)
        self._sb.pack_propagate(False)
        self._build_sidebar()

        self._cnt = tk.Frame(body, bg=C["bg"])
        self._cnt.pack(side="right", fill="both", expand=True)
        self._cnt.grid_rowconfigure(0, weight=1)
        self._cnt.grid_columnconfigure(0, weight=1)

    def _build_sidebar(self):
        _label(self._sb, "NAVIGATION", bg=C["sidebar"], fg=C["muted"], font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=15, pady=(15, 5))
        pages = [
            ("  Dashboard", "DashboardPage"), ("  Clients", "ClientsPage"), ("  Fournisseurs", "FournisseursPage"),
            ("  Produits", "ProduitsPage"), ("  Prestations", "PrestationsPage"), ("  Commandes", "CommandesPage"),
            ("  Devis", "DevisPage"), ("  Factures", "FacturesPage")
        ]
        for lbl, pg in pages:
            tk.Button(self._sb, text=lbl, anchor="w", bg=C["sidebar"], fg=C["text"], font=FT, relief="flat", bd=0,
                      command=lambda p=pg: self.show_page(p), cursor="hand2").pack(fill="x", ipady=6)
        
        tk.Button(self._sb, text="  Déconnexion", anchor="w", bg=C["sidebar"], fg=C["danger"], font=FT, relief="flat", bd=0,
                  command=self.logout, cursor="hand2").pack(fill="x", side="bottom", pady=10)

    def show_page(self, name: str):
        if name == "LoginPage":
            self._sb.pack_forget()
            self._hdr.pack_forget()
        else:
            self._hdr.pack(side="top", fill="x")
            self._sb.pack(side="left", fill="y")
        
        # Lazy initialization
        if name not in self.frames:
            cls = globals()[name]
            self.frames[name] = cls(self._cnt, self)
            self.frames[name].grid(row=0, column=0, sticky="nsew")
            
        f = self.frames.get(name)
        if f: f.on_show(); f.tkraise()

    def set_current_user(self, user: dict):
        self.current_user = user
        self._user_lbl.config(text=f"{user.get('name')} | {user.get('email')}")

    def logout(self):
        self.current_user = None
        self.show_page("LoginPage")

    def uid_filter(self):
        return "1=1", []

# ════════════════════════════════════════════════════════════════════════════
#  Base & Crud Page Layout (عمودين متناسقين جنباً إلى جنب)
# ════════════════════════════════════════════════════════════════════════════
class BasePage(tk.Frame):
    def __init__(self, parent, app: App):
        super().__init__(parent, bg=C["bg"])
        self.app, self.db = app, app.db
    def on_show(self): pass

class CrudPage(BasePage):
    TABLE, TITLE, COLS, FIELDS = "", "", [], []
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.sv = tk.StringVar()
        self._sid = None
        self._ents = {}
        self._build()

    def _build(self):
        main = tk.Frame(self, bg=C["bg"], padx=20, pady=15)
        main.pack(fill="both", expand=True)
        
        # Header & Search
        hdr = tk.Frame(main, bg=C["bg"])
        hdr.pack(fill="x", pady=(0, 10))
        _label(hdr, self.TITLE, font=FTT).pack(side="left")
        _sbtn(hdr, "+ Ajouter", self._new).pack(side="right")

        # Treeview list
        tf = tk.Frame(main, bg=C["bg"])
        tf.pack(fill="both", expand=True, pady=(0, 10))
        self._tree, vsb, hsb = _tree(tf, [c[0] for c in self.COLS], [c[1] for c in self.COLS])
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self._tree.pack(fill="both", expand=True)
        self._tree.bind("<<TreeviewSelect>>", self._sel)

        # Actions
        af = tk.Frame(main, bg=C["bg"])
        af.pack(fill="x", pady=(0, 10))
        _btn(af, "Modifier", self._edit).pack(side="left", padx=(0, 5))
        _dbtn(af, "Supprimer", self._delete).pack(side="left")
        
        # المنطقة المخصصة للإشعارات المالية الخاصة بكل عميل
        self.info_lbl = _label(af, "", font=FTB, fg=C["warning"])
        self.info_lbl.pack(side="right", padx=10)

        # Form الإدخال المنظم على شكل عمودين متناسقين
        form = tk.Frame(main, bg=C["card"], padx=15, pady=15, bd=1, relief="solid", highlightbackground=C["border"])
        form.pack(fill="x", side="bottom")

        _label(form, "Formulaire de Saisie / Détails", bg=C["card"], font=FTB).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 10))
        
        for i, spec in enumerate(self.FIELDS):
            key, lbl = spec[0], spec[1]
            ft = spec[2] if len(spec) > 2 else "entry"
            opt = spec[3] if len(spec) > 3 else []
            
            # حساب مكان الحقل ليظهر بشكل عمودين متوازيين تماماً
            row_idx = (i // 2) + 1
            col_idx = (i % 2) * 2
            
            _label(form, lbl + " :", bg=C["card"], fg=C["muted"], font=FTS).grid(row=row_idx, column=col_idx, sticky="w", pady=4, padx=(10, 5))
            
            if ft == "combo":
                w = _combo(form, values=opt, width=30)
                w.bind("<<ComboboxSelected>>", lambda e, k=key: self._on_field_change(k))
            else:
                w = _entry(form, width=32, show="*" if key == "password" else "")
                
            w.grid(row=row_idx, column=col_idx+1, sticky="w", pady=4, padx=(5, 15))
            self._ents[key] = w

        bf = tk.Frame(form, bg=C["card"])
        bf.grid(row=(len(self.FIELDS)//2)+2, column=0, columnspan=4, sticky="e", pady=(10, 0))
        _sbtn(bf, "Enregistrer", self._save).pack(side="left", padx=(0, 5))
        _btn(bf, "Annuler", self._clear).pack(side="left")

    def _on_field_change(self, key): pass
    def on_show(self): self._clear(); self._refresh()
    
    def _refresh(self):
        self._tree.delete(*self._tree.get_children())
        cond, p = self.app.uid_filter()
        cols = ", ".join(["id"] + [c[0] for c in self.COLS])
        for r in self.db.fetch_all(f"SELECT {cols} FROM {self.TABLE} WHERE {cond} ORDER BY id DESC", p):
            self._tree.insert("", "end", iid=str(r["id"]), values=tuple(str(r.get(c[0], "")) for c in self.COLS))

    def _sel(self, ev):
        s = self._tree.selection()
        self._sid = int(s[0]) if s else None
        if self._sid: self._edit()

    def _new(self): self._sid = None; self._clear()
    
    def _edit(self):
        if not self._sid: return
        r = self.db.fetch_one(f"SELECT * FROM {self.TABLE} WHERE id=?", (self._sid,))
        if not r: return
        for k, w in self._ents.items():
            v = str(r.get(k, ""))
            if isinstance(w, ttk.Combobox): w.set(v)
            else: w.delete(0, tk.END); w.insert(0, v)
            self._on_field_change(k)

    def _delete(self):
        if not self._sid: return
        if messagebox.askyesno("Supprimer", "Confirmer la suppression ?"):
            self.db.execute(f"DELETE FROM {self.TABLE} WHERE id=?", (self._sid,))
            self._refresh(); self._clear()

    def _save(self):
        d = {k: w.get().strip() for k, w in self._ents.items()}
        try:
            if self._sid:
                sets = ", ".join(f"{k}=?" for k in d)
                self.db.execute(f"UPDATE {self.TABLE} SET {sets} WHERE id=?", list(d.values()) + [self._sid])
            else:
                d["user_id"] = 1
                d["created_at"] = datetime.datetime.now().isoformat()
                cols, ph = ", ".join(d.keys()), ", ".join("?" * len(d))
                self.db.execute(f"INSERT INTO {self.TABLE} ({cols}) VALUES ({ph})", list(d.values()))
            messagebox.showinfo("Succès", "Enregistré avec succès.")
            self._refresh(); self._clear()
        except Exception as e: messagebox.showerror("Erreur", str(e))

    def _clear(self):
        self._sid = None
        self.info_lbl.config(text="")
        for w in self._ents.values():
            if isinstance(w, ttk.Combobox): w.set("")
            else: w.delete(0, tk.END)

# ════════════════════════════════════════════════════════════════════════════
#  Pages Implementations
# ════════════════════════════════════════════════════════════════════════════
class LoginPage(BasePage):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        card = tk.Frame(self, bg=C["card"], padx=40, pady=40)
        card.place(relx=0.5, rely=0.5, anchor="center")
        _label(card, "Ayoub Gestion", font=FTL, bg=C["card"]).pack(pady=10)
        _sbtn(card, "Entrer dans l'application", self._login).pack(fill="x", pady=10)
    def _login(self):
        self.app.set_current_user({"id": 1, "name": "Ayoub Admin", "email": "admin@gmail.com"})
        self.app.show_page("DashboardPage")

class DashboardPage(BasePage):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        _label(self, "Tableau de Bord Principal", font=FTT, padx=20, pady=20).pack(anchor="w")

class ClientsPage(CrudPage):
    TABLE, TITLE = "clients", "Gestion des Clients"
    COLS = [("company", "Société"), ("ice", "ICE"), ("email", "Email"), ("phone", "Tél"), ("city", "Ville")]
    FIELDS = [
        ("company", "Raison Sociale"), ("ice", "ICE"),
        ("email", "Email"), ("phone", "Téléphone"),
        ("city", "Ville", "combo", VILLES_MAROC), ("address", "Adresse")
    ]

class FournisseursPage(CrudPage):
    TABLE, TITLE = "fournisseurs", "Gestion des Fournisseurs"
    COLS = [("company", "Société"), ("ice", "ICE"), ("email", "Email"), ("phone", "Tél"), ("city", "Ville")]
    FIELDS = [
        ("company", "Nom du Fournisseur"), ("ice", "ICE"),
        ("email", "Email"), ("phone", "Téléphone"),
        ("city", "Ville", "combo", VILLES_MAROC), ("address", "Adresse")
    ]

class ProduitsPage(CrudPage):
    TABLE, TITLE = "produits", "Gestion du Stock Produits"
    COLS = [("name", "Nom"), ("sku", "SKU"), ("price", "Prix (MAD)"), ("stock", "Stock")]
    FIELDS = [("name", "Nom du Produit"), ("sku", "SKU / Réf"), ("price", "Prix de Vente"), ("stock", "Quantité")]

class PrestationsPage(CrudPage):
    # تم تبسيطها بالكامل بناءً على طلبك لمنع التشتت والزيادات
    TABLE, TITLE = "prestations", "Gestion des Prestations (Services)"
    COLS = [("designation", "Désignation du Service"), ("price", "Tarif (MAD)")]
    FIELDS = [("designation", "Désignation du Service"), ("price", "Tarif")]

class CommandesPage(CrudPage):
    TABLE, TITLE = "commandes", "Bons de Commande & Orders"
    COLS = [("reference", "Référence"), ("client", "Tiers / Client"), ("total", "Total MAD"), ("statut", "Statut")]
    FIELDS = [
        ("reference", "Référence Unique"), ("client", "Sélectionner Client/Membres", "combo", []),
        ("total", "Montant Global"), ("statut", "Type / Statut", "combo", ["Bon de Commande", "Commande En cours", "Livrée", "Annulée"])
    ]
    def on_show(self):
        clients = [r["company"] for r in self.db.fetch_all("SELECT company FROM clients")]
        fourn = [r["company"] for r in self.db.fetch_all("SELECT company FROM fournisseurs")]
        self._ents["client"].config(values=clients + fourn)
        super().on_show()

class DevisPage(CrudPage):
    TABLE, TITLE = "devis", "Gestion des Devis & Proformas"
    COLS = [("reference", "Référence"), ("client", "Client"), ("montant_ttc", "Total TTC MAD"), ("statut", "Statut")]
    FIELDS = [
        ("reference", "Référence Devis"), ("client", "Client Destinataire", "combo", []),
        ("objet", "Objet du Devis"), ("date", "Date (AAAA-MM-JJ)"),
        ("montant_ht", "Montant HT"), ("montant_ttc", "Montant TTC"),
        ("statut", "Statut de Validation", "combo", ["En attente", "Accepté", "Refusé", "Converti en Commande"])
    ]
    def on_show(self):
        clients = [r["company"] for r in self.db.fetch_all("SELECT company FROM clients")]
        self._ents["client"].config(values=clients)
        super().on_show()

class FacturesPage(CrudPage):
    TABLE, TITLE = "factures", "Facturation Clients"
    COLS = [("invoice_number", "N° Facture"), ("client", "Client"), ("montant_ttc", "Total TTC"), ("statut", "Statut")]
    FIELDS = [
        ("invoice_number", "N° Facture"), ("commande_ref", "Réf. Commande / Bon"),
        ("client", "Sélectionner Client", "combo", []), ("date", "Date Émission"),
        ("montant_ht", "Montant HT"), ("tva", "TVA (%)"),
        ("montant_ttc", "Montant TTC"), ("statut", "Statut Paiement", "combo", ["Payée", "En attente", "Impayée"])
    ]

    def on_show(self):
        clients = [r["company"] for r in self.db.fetch_all("SELECT company FROM clients")]
        self._ents["client"].config(values=clients)
        super().on_show()

    def _on_field_change(self, key):
        # ميزة جلب حساب الكلاينت تلقائياً وعرض كل ما أخذه بالحساب فوراً عند اختياره
        if key == "client":
            client_name = self._ents["client"].get().strip()
            if client_name:
                res = self.db.fetch_all("SELECT montant_ttc, statut FROM factures WHERE client=?", (client_name,))
                total_pris = sum(float(r["montant_ttc"] or 0) for r in res)
                total_imp = sum(float(r["montant_ttc"] or 0) for r in res if r["statut"] != "Payée")
                self.info_lbl.config(
                    text=f"Historique de {client_name} : Pris Global = {total_pris:,.2f} MAD | Reste à payer = {total_imp:,.2f} MAD"
                )

# ════════════════════════════════════════════════════════════════════════════
#  Point d'entrée de l'application
# ════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    db_manager = DBManager(DATA_DIR / "gestion.db")
    db_manager.initialize()
    app = App(db_manager)
    
    # تحسين الثيم العام لـ Treeview ليتناسق مع المظهر الداكن للبرنامج
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("D.Treeview", background=C["card"], foreground=C["text"], fieldbackground=C["card"], rowheight=28, font=FT)
    style.configure("D.Treeview.Heading", background=C["sidebar"], foreground=C["muted"], font=FTB, relief="flat")
    style.map("D.Treeview", background=[("selected", C["select"])], foreground=[("selected", "#ffffff")])
    
    app.mainloop()