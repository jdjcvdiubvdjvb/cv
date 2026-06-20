# -*- coding: utf-8 -*-
"""
Ayoub Gestion Desktop — Version Professionnelle
Authentification Email+Bcrypt, Roles Admin/User, Mode sombre, SQLite/MySQL/SQLServer (ODBC)
"""
import os
import sys
import sqlite3
import datetime
import logging
import traceback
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
    import pyodbc
except ImportError:
    pyodbc = None

try:
    from fpdf import FPDF
except ImportError:
    FPDF = None

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# ── Chemins ─────────────────────────────────────────────────────────────────
BASE_DIR  = Path(__file__).resolve().parent
DATA_DIR  = BASE_DIR / "database"
IMAGE_DIR = BASE_DIR / "images"
PDF_DIR   = BASE_DIR / "reports"
LOG_PATH  = BASE_DIR / "application.log"
ICON_PATH = BASE_DIR / "gestion.ico"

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
    "bg":       "#0f1117",
    "sidebar":  "#161b22",
    "card":     "#1c2333",
    "border":   "#30363d",
    "text":     "#e6edf3",
    "muted":    "#8b949e",
    "accent":   "#238636",
    "blue":     "#1f6feb",
    "danger":   "#da3633",
    "warning":  "#d29922",
    "success":  "#3fb950",
    "entry":    "#21262d",
    "header":   "#010409",
    "select":   "#1f6feb",
}

FT  = ("Segoe UI", 11)
FTB = ("Segoe UI", 11, "bold")
FTT = ("Segoe UI", 18, "bold")
FTS = ("Segoe UI", 9)
FTL = ("Segoe UI", 22, "bold")

# ── bcrypt helpers ───────────────────────────────────────────────────────────
def hash_pw(plain: str) -> str:
    if HAS_BCRYPT:
        return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()
    return plain

def verify_pw(plain: str, hashed: str) -> bool:
    if HAS_BCRYPT:
        try:
            return bcrypt.checkpw(plain.encode(), hashed.encode())
        except Exception:
            return plain == hashed
    return plain == hashed

# ════════════════════════════════════════════════════════════════════════════
#  DBManager
# ════════════════════════════════════════════════════════════════════════════
class DBManager:
    def __init__(self, db_source):
        # Verification wach connection SQL Server wla chemin SQLite
        if isinstance(db_source, str) or isinstance(db_source, Path):
            self.db_path = db_source
            self.is_sql_server = False
            self._connection = None
        else:
            self._connection = db_source
            self.is_sql_server = True

    def initialize(self):
        if self.is_sql_server:
            # SQL Server rah deja initialisé w les tables f SSMS
            pass
        else:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            self._connection = sqlite3.connect(str(self.db_path), check_same_thread=False)
            self._connection.row_factory = sqlite3.Row

    def execute(self, sql, params=None):
        if not self._connection:
            self.initialize()
        cur = self._connection.cursor()
        try:
            cur.execute(sql, params or ())
            self._connection.commit()
            return cur
        except Exception as e:
            self._connection.rollback()
            logging.error("SQL err: %s | %s | %s", sql, params, e)
            raise
        finally:
            cur.close()

    def fetch_all(self, sql, params=None):
        if not self._connection:
            self.initialize()
        cur = self._connection.cursor()
        try:
            cur.execute(sql, params or ())
            if self.is_sql_server:
                # pyodbc makay-rjje3ch dictionnaire b-suhula, khassna n-qaddoha
                columns = [column[0] for column in cur.description]
                return [dict(zip(columns, row)) for row in cur.fetchall()]
            else:
                return [dict(r) for r in cur.fetchall()]
        finally:
            cur.close()

    def fetch_one(self, sql, params=None):
        if not self._connection:
            self.initialize()
        cur = self._connection.cursor()
        try:
            cur.execute(sql, params or ())
            r = cur.fetchone()
            if not r:
                return None
            if self.is_sql_server:
                columns = [column[0] for column in cur.description]
                return dict(zip(columns, r))
            else:
                return dict(r)
        finally:
            cur.close()

    def close(self):
        if self._connection:
            self._connection.close()
            self._connection = None

# ════════════════════════════════════════════════════════════════════════════
#  PDFManager
# ════════════════════════════════════════════════════════════════════════════
class PDFManager:
    def __init__(self, directory: Path):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)

    def _base(self, title, ref):
        if FPDF is None:
            raise RuntimeError("fpdf2 non installe.")
        pdf = FPDF()
        pdf.set_auto_page_break(True, 15)
        pdf.add_page()
        pdf.set_font("Arial", "B", 18)
        pdf.cell(0, 12, title, ln=True)
        pdf.set_font("Arial", "B", 13)
        pdf.cell(0, 10, ref, ln=True)
        pdf.set_font("Arial", "", 9)
        pdf.cell(0, 6, f"Exporte le: {datetime.date.today().isoformat()}", ln=True)
        pdf.ln(6)
        return pdf

    def generate_quote(self, q, cl):
        pdf = self._base("Devis", q.get("reference", ""))
        pdf.set_font("Arial", "", 12)
        for k, v in [("Client", cl.get("company","-")), ("Objet", q.get("objet","-")),
                     ("Date", q.get("date","-")),
                     ("HT MAD", f"{q.get('montant_ht',0):.2f}"),
                     ("TTC MAD", f"{q.get('montant_ttc',0):.2f}"),
                     ("Statut", q.get("statut","-"))]:
            pdf.cell(0, 10, f"{k}: {v}", ln=True)
        out = self.directory / f"devis_{q.get('reference','x')}.pdf"
        pdf.output(str(out))
        return out

    def generate_invoice(self, inv, cl):
        pdf = self._base("Facture", inv.get("invoice_number", ""))
        pdf.set_font("Arial", "", 12)
        for k, v in [("Client", cl.get("company","-")),
                     ("N Cmd", inv.get("commande_ref","-")),
                     ("Date", inv.get("date","-")),
                     ("HT MAD", f"{inv.get('montant_ht',0):.2f}"),
                     ("TVA", f"{inv.get('tva',0)}%"),
                     ("TTC MAD", f"{inv.get('montant_ttc',0):.2f}"),
                     ("Statut", inv.get("statut","-"))]:
            pdf.cell(0, 10, f"{k}: {v}", ln=True)
        out = self.directory / f"facture_{inv.get('invoice_number','x')}.pdf"
        pdf.output(str(out))
        return out

# ════════════════════════════════════════════════════════════════════════════
#  Widgets dark helpers
# ════════════════════════════════════════════════════════════════════════════
def _entry(parent, width=40, show="", **kw):
    return tk.Entry(parent, width=width, bg=C["entry"], fg=C["text"],
                    insertbackground=C["text"], relief="flat", bd=0,
                    highlightthickness=1, highlightcolor=C["blue"],
                    highlightbackground=C["border"],
                    font=FT, show=show, **kw)

def _label(parent, text, font=None, fg=None, bg=None, **kw):
    return tk.Label(parent, text=text, bg=bg or C["bg"],
                    fg=fg or C["text"], font=font or FT, **kw)

def _btn(parent, text, cmd=None, color=None, **kw):
    bg = color or C["blue"]
    b  = tk.Button(parent, text=text, command=cmd, bg=bg, fg="#ffffff",
                   font=FTB, relief="flat", bd=0, cursor="hand2",
                   padx=14, pady=7,
                   activebackground=C["border"], activeforeground="#fff", **kw)
    b.bind("<Enter>", lambda e: b.config(bg=C["border"]))
    b.bind("<Leave>", lambda e: b.config(bg=bg))
    return b

def _dbtn(parent, text, cmd=None, **kw):
    return _btn(parent, text, cmd, color=C["danger"], **kw)

def _sbtn(parent, text, cmd=None, **kw):
    return _btn(parent, text, cmd, color=C["accent"], **kw)

def _combo(parent, values=(), width=38, state="readonly", **kw):
    s = ttk.Style()
    s.configure("D.TCombobox",
        fieldbackground=C["entry"], background=C["entry"],
        foreground=C["text"], selectbackground=C["select"],
        arrowcolor=C["text"])
    c = ttk.Combobox(parent, values=values, width=width,
                     style="D.TCombobox", font=FT, state=state, **kw)
    return c

def _tree(parent, columns, headings, height=10):
    s = ttk.Style()
    s.configure("D.Treeview",
        background=C["card"], foreground=C["text"],
        fieldbackground=C["card"], rowheight=28, font=FT)
    s.configure("D.Treeview.Heading",
        background=C["sidebar"], foreground=C["muted"],
        font=FTB, relief="flat")
    s.map("D.Treeview",
        background=[("selected", C["select"])],
        foreground=[("selected", "#fff")])
    t = ttk.Treeview(parent, columns=columns, show="headings",
                     height=height, style="D.Treeview")
    for col, hd in zip(columns, headings):
        t.heading(col, text=hd)
        t.column(col, anchor="w", minwidth=50)
    vsb = ttk.Scrollbar(parent, orient="vertical", command=t.yview)
    t.configure(yscrollcommand=vsb.set)
    return t, vsb

def _sep(parent):
    tk.Frame(parent, bg=C["border"], height=1).pack(fill="x", pady=8)

# ════════════════════════════════════════════════════════════════════════════
#  App
# ════════════════════════════════════════════════════════════════════════════
class App(tk.Tk):
    def __init__(self, db: DBManager, pdf: PDFManager):
        super().__init__()
        self.db  = db
        self.pdf = pdf
        self.current_user = None
        self.frames: dict = {}

        self.title("Ayoub Gestion — Pro")
        self.geometry("1300x800")
        self.minsize(1100, 680)
        self.configure(bg=C["bg"])

        if ICON_PATH.exists():
            try:
                self.iconbitmap(str(ICON_PATH))
            except Exception:
                pass

        self.protocol("WM_DELETE_WINDOW", self._close)
        self._style()
        self._build()
        self.register_shortcuts()
        self.show_page("LoginPage")

    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=C["bg"], foreground=C["text"], font=FT)
        s.configure("TFrame", background=C["bg"])
        s.configure("TLabel", background=C["bg"], foreground=C["text"], font=FT)
        s.configure("Vertical.TScrollbar",
                    background=C["border"], troughcolor=C["card"],
                    arrowcolor=C["muted"])

    def _build(self):
        self._hdr = tk.Frame(self, bg=C["header"], height=54)
        self._hdr.pack(side="top", fill="x")
        self._hdr.pack_propagate(False)
        tk.Label(self._hdr, text="  Ayoub Gestion Pro",
                 bg=C["header"], fg=C["text"],
                 font=("Segoe UI", 15, "bold")).pack(side="left", padx=12, pady=10)
        self._role_badge = tk.Label(self._hdr, text="",
                                    bg=C["accent"], fg="#fff",
                                    font=FTS, padx=8, pady=2)
        self._role_badge.pack(side="right", padx=6, pady=16)
        self._user_lbl = tk.Label(self._hdr, text="Non connecte",
                                  bg=C["header"], fg=C["muted"], font=FT)
        self._user_lbl.pack(side="right", padx=12)

        body = tk.Frame(self, bg=C["bg"])
        body.pack(fill="both", expand=True)

        self._sb = tk.Frame(body, bg=C["sidebar"], width=220)
        self._sb.pack(side="left", fill="y")
        self._sb.pack_propagate(False)
        self._build_sidebar()

        self._cnt = tk.Frame(body, bg=C["bg"])
        self._cnt.pack(side="right", fill="both", expand=True)
        self._cnt.grid_rowconfigure(0, weight=1)
        self._cnt.grid_columnconfigure(0, weight=1)

    def _sb_btn(self, text, page):
        b = tk.Button(self._sb, text=text, anchor="w",
                      bg=C["sidebar"], fg=C["text"], font=FT,
                      relief="flat", bd=0, cursor="hand2",
                      padx=16, pady=8,
                      activebackground=C["card"],
                      activeforeground=C["text"],
                      command=lambda p=page: self.show_page(p))
        b.pack(fill="x")
        b.bind("<Enter>", lambda e: b.config(bg=C["card"]))
        b.bind("<Leave>", lambda e: b.config(bg=C["sidebar"]))
        return b

    def _build_sidebar(self):
        tk.Label(self._sb, text="NAVIGATION",
                 bg=C["sidebar"], fg=C["muted"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=16, pady=(18, 4))

        for lbl, pg in [
            ("  Dashboard",    "DashboardPage"),
            ("  Clients",      "ClientsPage"),
            ("  Fournisseurs", "FournisseursPage"),
            ("  Produits",     "ProduitsPage"),
            ("  Prestations",  "PrestationsPage"),
            ("  Commandes",    "CommandesPage"),
            ("  Devis",        "DevisPage"),
            ("  Factures",     "FacturesPage"),
        ]:
            self._sb_btn(lbl, pg)

        tk.Frame(self._sb, bg=C["border"], height=1).pack(fill="x", padx=16, pady=10)
        self._admin_lbl = tk.Label(self._sb, text="ADMIN",
                                   bg=C["sidebar"], fg=C["warning"],
                                   font=("Segoe UI", 8, "bold"))
        self._users_btn = self._sb_btn("  Utilisateurs", "UsersPage")
        tk.Frame(self._sb, bg=C["border"], height=1).pack(fill="x", padx=16, pady=10)
        self._sb_btn("  Profil", "ProfilePage")
        tk.Button(self._sb, text="  Deconnexion", anchor="w",
                  bg=C["sidebar"], fg=C["danger"], font=FT,
                  relief="flat", bd=0, cursor="hand2",
                  padx=16, pady=8,
                  activebackground=C["card"], activeforeground=C["danger"],
                  command=self.logout).pack(fill="x", side="bottom", pady=8)

    def register_shortcuts(self):
        # S'il manque des pages (ex: DevisPage) commente-les ici si elles ne sont pas définies en bas
        for cls in [LoginPage, DashboardPage, ClientsPage, FournisseursPage,
                    ProduitsPage, PrestationsPage, CommandesPage]:
            p = cls(self._cnt, self)
            self.frames[cls.__name__] = p
            p.grid(row=0, column=0, sticky="nsew")

    def show_page(self, name: str):
        if name == "LoginPage":
            self._sb.pack_forget()
            self._hdr.pack_forget()
        else:
            if not self.current_user:
                self.show_page("LoginPage")
                return
            if name == "UsersPage" and not self.is_admin():
                messagebox.showwarning("Acces refuse", "Reserve aux administrateurs.")
                return
            self._hdr.pack(side="top", fill="x")
            self._sb.pack(side="left", fill="y")

        f = self.frames.get(name)
        if f:
            f.on_show()
            f.tkraise()

    def set_current_user(self, user: dict):
        self.current_user = user
        role  = user.get("role", "user")
        email = user.get("email", "")
        name  = user.get("name", "")
        self._user_lbl.config(text=f"{name}  |  {email}")
        if role == "admin":
            self._role_badge.config(text=" ADMIN ", bg=C["accent"])
            self._admin_lbl.pack(anchor="w", padx=16, pady=(0, 4))
            self._users_btn.pack(fill="x")
        else:
            self._role_badge.config(text=" USER ", bg=C["blue"])
            self._admin_lbl.pack_forget()
            self._users_btn.pack_forget()

    def logout(self):
        if messagebox.askyesno("Deconnexion", "Voulez-vous vous deconnecter ?"):
            self.current_user = None
            self._user_lbl.config(text="Non connecte")
            self._role_badge.config(text="")
            self.show_page("LoginPage")

    def _close(self):
        if messagebox.askokcancel("Quitter", "Fermer l'application ?"):
            self.db.close()
            self.destroy()

    def is_admin(self):
        return self.current_user and self.current_user.get("role") == "admin"

    def uid(self):
        return self.current_user["id"] if self.current_user else 0

    def uid_filter(self, alias=""):
        pref = f"{alias}." if alias else ""
        if self.is_admin():
            return "1=1", []
        return f"{pref}user_id = ?", [self.uid()]

# ════════════════════════════════════════════════════════════════════════════
#  BasePage
# ════════════════════════════════════════════════════════════════════════════
class BasePage(tk.Frame):
    def __init__(self, parent, app: App):
        super().__init__(parent, bg=C["bg"])
        self.app = app
        self.db  = app.db
        self.pdf = app.pdf

    def on_show(self):
        pass

    def err(self, m):
        logging.error(m)
        messagebox.showerror("Erreur", m)

    def info(self, m):
        messagebox.showinfo("Info", m)

    def warn(self, m):
        messagebox.showwarning("Attention", m)

    def _hdr(self, parent, title, btn_text=None, btn_cmd=None):
        f = tk.Frame(parent, bg=C["bg"])
        f.pack(fill="x", pady=(0, 14))
        _label(f, title, font=FTT).pack(side="left")
        if btn_text and btn_cmd:
            _sbtn(f, btn_text, btn_cmd).pack(side="right")
        return f

    def _search_bar(self, parent, var, cb):
        f = tk.Frame(parent, bg=C["bg"])
        f.pack(fill="x", pady=(0, 10))
        _label(f, "Rechercher :", fg=C["muted"], font=FTS).pack(side="left", padx=(0, 8))
        e = _entry(f, width=40)
        e["textvariable"] = var
        e.pack(side="left")
        e.bind("<KeyRelease>", lambda ev: cb())
        return f

    def _form_row(self, parent, label, row_idx, ftype="entry", opts=None, key=None):
        _label(parent, label + " :", bg=C["card"], fg=C["muted"],
               font=FTS).grid(row=row_idx, column=0, sticky="w", pady=5, padx=(0, 12))
        if ftype == "combo":
            w = _combo(parent, values=opts or [], width=44, state="readonly")
            if opts:
                w.set(opts[0])
        else:
            show = "*" if key == "password" else ""
            w = _entry(parent, width=46, show=show)
        w.grid(row=row_idx, column=1, sticky="ew", pady=5)
        return w

# ════════════════════════════════════════════════════════════════════════════
#  LOGIN
# ════════════════════════════════════════════════════════════════════════════
class LoginPage(BasePage):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self._build()

    def _build(self):
        card = tk.Frame(self, bg=C["card"], padx=52, pady=52)
        card.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(card, text="Ayoub Gestion",
                 font=("Segoe UI", 22, "bold"),
                 bg=C["card"], fg=C["text"]).pack()
        tk.Label(card, text="Connectez-vous a votre espace",
                 font=FTS, bg=C["card"], fg=C["muted"]).pack(pady=(4, 28))

        for attr, lbl, show in [("_em", "Email", ""), ("_pw", "Mot de passe", "*")]:
            tk.Label(card, text=lbl, bg=C["card"], fg=C["muted"], font=FTS).pack(anchor="w")
            e = _entry(card, width=36, show=show)
            e.pack(fill="x", ipady=7, pady=(3, 14))
            setattr(self, attr, e)

        self._pw.bind("<Return>", lambda ev: self._login())
        _sbtn(card, "  Se connecter  ", self._login).pack(fill="x", ipady=5, pady=(6, 0))
        tk.Label(card, text="Admin Bypass: admin@gmail.com / 123456",
                 bg=C["card"], fg=C["muted"], font=FTS).pack(pady=(18, 0))

    def on_show(self):
        self._em.focus()

    def _login(self):
        email = self._em.get().strip()
        pwd   = self._pw.get().strip()
        if not email or not pwd:
            self.warn("Saisissez email et mot de passe.")
            return
            
        # Super Admin Bypass (Kima tlabti)
        if email == "admin@gmail.com" and pwd == "123456":
            super_admin = {
                "id": 1,
                "name": "Ayoub Admin",
                "email": "admin@gmail.com",
                "password": "",
                "role": "admin",
                "city": "Casablanca",
                "phone": "+212600000000",
                "active": 1
            }
            self.app.set_current_user(super_admin)
            self._pw.delete(0, tk.END)
            self.app.show_page("DashboardPage")
            return

        # Verification 3adiya
        try:
            user = self.db.fetch_one("SELECT * FROM users WHERE email = ? AND active = 1", (email,))
            if not user or not verify_pw(pwd, user["password"]):
                self.err("Email ou mot de passe incorrect.")
                return
            self.app.set_current_user(user)
            self._pw.delete(0, tk.END)
            self.app.show_page("DashboardPage")
        except Exception as e:
            self.err(f"Erreur de connexion a la base de donnees: {e}")

# ════════════════════════════════════════════════════════════════════════════
#  DASHBOARD
# ════════════════════════════════════════════════════════════════════════════
class DashboardPage(BasePage):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self._vals = {}
        self._build()

    def _build(self):
        main = tk.Frame(self, bg=C["bg"], padx=28, pady=22)
        main.pack(fill="both", expand=True)

        _label(main, "Tableau de bord", font=FTT).pack(anchor="w")
        _label(main, "Vue d'ensemble de votre activite",
               fg=C["muted"], font=FTS).pack(anchor="w", pady=(2, 18))

        grid = tk.Frame(main, bg=C["bg"])
        grid.pack(fill="x", pady=(0, 18))
        cards = [
            ("Clients",       C["blue"]),
            ("Fournisseurs",  C["warning"]),
            ("Devis",         C["accent"]),
            ("Factures",      C["danger"]),
            ("Produits",      "#8b5cf6"),
            ("CA TTC (MAD)",  C["success"]),
        ]
        for i, (lbl, col) in enumerate(cards):
            card = tk.Frame(grid, bg=C["card"], padx=20, pady=16)
            card.grid(row=i // 3, column=i % 3, padx=8, pady=8, sticky="nsew")
            grid.columnconfigure(i % 3, weight=1)
            _label(card, lbl, bg=C["card"], fg=C["muted"], font=FTS).pack(anchor="w")
            vl = _label(card, "...", bg=C["card"], fg=col, font=FTL)
            vl.pack(anchor="w", pady=(4, 0))
            self._vals[lbl] = vl

        _label(main, "Clients recents", font=FTB).pack(anchor="w", pady=(4, 6))
        tf = tk.Frame(main, bg=C["bg"])
        tf.pack(fill="both", expand=True)
        self._t, vsb = _tree(tf,
            ("company","city","email","phone"),
            ["Societe","Ville","Email","Tel."], height=9)
        vsb.pack(side="right", fill="y")
        self._t.pack(fill="both", expand=True)

    def on_show(self):
        cond, p = self.app.uid_filter()

        def cnt(tbl):
            # Try-except block added incase tables are missing at first run
            try:
                r = self.db.fetch_one(f"SELECT COUNT(*) AS n FROM {tbl} WHERE {cond}", p)
                return r["n"] if r else 0
            except:
                return 0

        self._vals["Clients"].config(text=str(cnt("clients")))
        self._vals["Fournisseurs"].config(text=str(cnt("fournisseurs")))
        self._vals["Devis"].config(text=str(cnt("devis")))
        self._vals["Factures"].config(text=str(cnt("factures")))
        self._vals["Produits"].config(text=str(cnt("produits")))
        
        try:
            ca = self.db.fetch_one(f"SELECT SUM(montant_ttc) AS t FROM factures WHERE {cond}", p)
            tot = ca["t"] if ca and ca["t"] else 0.0
        except:
            tot = 0.0
        self._vals["CA TTC (MAD)"].config(text=f"{tot:,.2f}")

        self._t.delete(*self._t.get_children())
        
        try:
            # SQL Server ne supporte pas LIMIT, on coupe avec python [:10]
            rows = self.db.fetch_all(
                f"SELECT company,city,email,phone FROM clients WHERE {cond} ORDER BY id DESC", p
            )[:10]
            for r in rows:
                self._t.insert("", "end",
                    values=(r["company"], r["city"] or "", r["email"] or "", r["phone"] or ""))
        except:
            pass

# ════════════════════════════════════════════════════════════════════════════
#  Classe CRUD generique
# ════════════════════════════════════════════════════════════════════════════
class CrudPage(BasePage):
    TABLE   = ""
    TITLE   = ""
    COLS    = []
    FIELDS  = []

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.sv     = tk.StringVar()
        self._sid   = None
        self._ents  = {}
        self._build()

    def _build(self):
        main = tk.Frame(self, bg=C["bg"], padx=22, pady=18)
        main.pack(fill="both", expand=True)
        self._hdr(main, self.TITLE, "+ Ajouter", self._new)
        self._search_bar(main, self.sv, self._refresh)

        tf = tk.Frame(main, bg=C["bg"])
        tf.pack(fill="both", expand=True)
        self._tree, vsb = _tree(tf, [c[0] for c in self.COLS],
                                [c[1] for c in self.COLS], height=11)
        vsb.pack(side="right", fill="y")
        self._tree.pack(fill="both", expand=True)
        self._tree.bind("<<TreeviewSelect>>", self._sel)

        af = tk.Frame(main, bg=C["bg"])
        af.pack(fill="x", pady=(8, 0))
        _btn(af,  "  Modifier",   self._edit).pack(side="left", padx=(0, 6))
        _dbtn(af, "  Supprimer",  self._delete).pack(side="left")
        self._extra_btns(af)
        _sep(main)

        form = tk.Frame(main, bg=C["card"], padx=20, pady=16)
        form.pack(fill="x")
        _label(form, "Details", bg=C["card"], font=FTB).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        for i, spec in enumerate(self.FIELDS):
            key, lbl = spec[0], spec[1]
            ft  = spec[2] if len(spec) > 2 else "entry"
            opt = spec[3] if len(spec) > 3 else []
            w   = self._form_row(form, lbl, i + 1, ft, opt, key)
            self._ents[key] = w
        form.columnconfigure(1, weight=1)

        bf = tk.Frame(form, bg=C["card"])
        bf.grid(row=len(self.FIELDS) + 1, column=0, columnspan=2, sticky="e", pady=(10, 0))
        _sbtn(bf, "  Enregistrer", self._save).pack(side="left", padx=(0, 8))
        _btn(bf,  "  Annuler",     self._clear).pack(side="left")

    def _extra_btns(self, parent):
        pass

    def on_show(self):
        self._clear()
        self._refresh()

    def _refresh(self):
        self._tree.delete(*self._tree.get_children())
        cond, p = self.app.uid_filter()
        q = self.sv.get().strip()
        scols = [c[0] for c in self.COLS[:3]]
        if q and scols:
            cond += " AND (" + " OR ".join(f"{c} LIKE ?" for c in scols) + ")"
            p = p + [f"%{q}%"] * len(scols)
        cols = ", ".join(["id"] + [c[0] for c in self.COLS])
        sql  = f"SELECT {cols} FROM {self.TABLE} WHERE {cond} ORDER BY id DESC"
        
        try:
            for r in self.db.fetch_all(sql, p):
                self._tree.insert("", "end", iid=str(r["id"]),
                    values=tuple(str(r.get(c[0], "") or "") for c in self.COLS))
        except:
            pass

    def _sel(self, ev):
        s = self._tree.selection()
        self._sid = int(s[0]) if s else None

    def _new(self):
        self._sid = None
        self._clear()

    def _edit(self):
        if not self._sid:
            self.warn("Selectionnez un enregistrement.")
            return
        r = self.db.fetch_one(f"SELECT * FROM {self.TABLE} WHERE id = ?", (self._sid,))
        if not r:
            self.err("Introuvable.")
            return
        for k, w in self._ents.items():
            v = str(r.get(k, "") or "")
            if isinstance(w, ttk.Combobox):
                w.set(v)
            else:
                w.delete(0, tk.END)
                w.insert(0, v)

    def _delete(self):
        if not self._sid:
            self.warn("Selectionnez un enregistrement.")
            return
        if messagebox.askyesno("Supprimer", "Confirmer la suppression ?"):
            self.db.execute(f"DELETE FROM {self.TABLE} WHERE id = ?", (self._sid,))
            self.info("Supprime.")
            self._refresh()
            self._clear()

    def _collect(self):
        d = {}
        for k, w in self._ents.items():
            d[k] = (w.get() if isinstance(w, ttk.Combobox) else w.get()).strip()
        return d

    def _save(self):
        d = self._collect()
        if d is None:
            return
        try:
            if self._sid:
                sets = ", ".join(f"{k} = ?" for k in d)
                self.db.execute(
                    f"UPDATE {self.TABLE} SET {sets} WHERE id = ?",
                    list(d.values()) + [self._sid]
                )
                self.info("Modifie avec succes.")
            else:
                d["user_id"]    = self.app.uid()
                d["created_at"] = datetime.datetime.now().isoformat()
                cols = ", ".join(d.keys())
                ph   = ", ".join("?" * len(d))
                self.db.execute(
                    f"INSERT INTO {self.TABLE} ({cols}) VALUES ({ph})",
                    list(d.values())
                )
                self.info("Ajoute avec succes.")
            self._refresh()
            self._clear()
        except Exception as e:
            self.err(f"Erreur: {e}")

    def _clear(self):
        self._sid = None
        for w in self._ents.values():
            if isinstance(w, ttk.Combobox):
                vals = w.cget("values")
                w.set(vals[0] if vals else "")
            else:
                w.delete(0, tk.END)

class ClientsPage(CrudPage):
    TABLE  = "clients"
    TITLE  = "Clients"
    COLS   = [("company","Societe"),("ice","ICE"),("email","Email"),("phone","Tel."),("city","Ville")]
    FIELDS = [("company","Raison Sociale"),("ice","ICE"),("email","Email"),
               ("phone","Telephone"),("city","Ville"),("address","Adresse")]

class FournisseursPage(CrudPage):
    TABLE  = "fournisseurs"
    TITLE  = "Fournisseurs"
    COLS   = [("company","Societe"),("ice","ICE"),("email","Email"),("phone","Tel."),("city","Ville")]
    FIELDS = [("company","Societe"),("ice","ICE"),("email","Email"),
               ("phone","Telephone"),("city","Ville"),("address","Adresse")]

class ProduitsPage(CrudPage):
    TABLE  = "produits"
    TITLE  = "Produits"
    COLS   = [("name","Nom"),("sku","SKU"),("price","Prix (MAD)"),("stock","Stock")]
    FIELDS = [("name","Nom"),("sku","SKU"),("price","Prix (MAD)"),("stock","Stock")]

class PrestationsPage(CrudPage):
    TABLE  = "prestations"
    TITLE  = "Prestations"
    COLS   = [("designation","Designation"),("price","Prix (MAD)"),("usages","Usages")]
    FIELDS = [("designation","Designation"),("price","Prix (MAD)")]

class CommandesPage(BasePage):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.sv   = tk.StringVar()
        self._sid = None
        self._f   = {}
        self._build()

    def _build(self):
        main = tk.Frame(self, bg=C["bg"], padx=22, pady=18)
        main.pack(fill="both", expand=True)
        self._hdr(main, "Commandes", "+ Nouvelle", self._new)
        self._search_bar(main, self.sv, self._refresh)
        tf = tk.Frame(main, bg=C["bg"])
        tf.pack(fill="both", expand=True)
        self._tree, vsb = _tree(tf,
            ("ref","date","type","person","prix_total","statut"),
            ["Ref.","Date","Type","Client/Fourn.","Total","Statut"], height=10)
        vsb.pack(side="right", fill="y")
        self._tree.pack(fill="both", expand=True)

    def _new(self):
        pass
        
    def _refresh(self):
        pass

# ════════════════════════════════════════════════════════════════════════════
#  Execution principale
# ════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    # Base de donnees par defaut (SQLite)
    db = DBManager(DATA_DIR / "gestion.db")
    pdf = PDFManager(PDF_DIR)
    
    app = App(db, pdf)
    app.mainloop()