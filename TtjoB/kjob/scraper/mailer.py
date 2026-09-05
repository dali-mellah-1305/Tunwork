"""
Module d'envoi d'email — QuickHire Intelligence
────────────────────────────────────────────────
• Notification de succès : nouvelles offres IT (design premium)
• Notification d'erreur   : scraping échoué / exception (design alerte rouge)
• Multi-destinataires     : abdelkarim.mars@gmail.com + aayed8815@gmail.com
"""

import smtplib
import ssl
import traceback
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from typing import Optional, List
import pandas as pd

# ─── Configuration SMTP ───────────────────────────────────────────────────────
SMTP_HOST     = "smtp.gmail.com"
SMTP_PORT     = 587
SMTP_USER     = "ayied.ayied2003@gmail.com"
SMTP_PASSWORD = "ybetmtdpibxecpca"

# ─── Destinataires ────────────────────────────────────────────────────────────
DEFAULT_RECIPIENT  = "abdelkarim.mars@gmail.com"
RECIPIENTS: List[str] = [
    "abdelkarim.mars@gmail.com",
    "aayed8815@gmail.com",
]

# ─── Mots-clés IT ─────────────────────────────────────────────────────────────
IT_KEYWORDS = [
    "développeur", "developpeur", "informatique", "logiciel", "software",
    "python", "java", "javascript", "web", "frontend", "backend", "fullstack",
    "full stack", "full-stack", "devops", "cloud", "linux", "réseau", "reseau",
    "data", "machine learning", "ia", "intelligence artificielle", "cybersécurité",
    "cybersecurite", "sécurité informatique", "it ", "tech", "engineer",
    "ingénieur", "ingenieur", "système", "systeme", "erp", "sap", "crm",
    "database", "base de données", "administrateur", "admin système",
    "architecte", "mobile", "android", "ios", "flutter", "react", "angular",
    "node", "php", "ruby", "go ", "rust", "c++", "c#", ".net", "sql",
    "nosql", "mongodb", "postgresql", "mysql", "docker", "kubernetes",
    "scrum", "agile", "qa", "test", "analyste", "bi ", "power bi",
    "digitalisation", "digital", "it manager", "cto", "dsi", "chef de projet",
    "project manager", "helpdesk", "support technique",
]

# ─── Couleurs par source ──────────────────────────────────────────────────────
SOURCE_COLORS = {
    "Keejob":         {"bg": "#7c3aed", "light": "#ede9fe", "text": "#5b21b6"},
    "TunisieTravail": {"bg": "#0284c7", "light": "#e0f2fe", "text": "#0369a1"},
}
DEFAULT_COLOR = {"bg": "#64748b", "light": "#f1f5f9", "text": "#475569"}

CONTRACT_ICONS = {
    "CDI": "🏢", "CDD": "📆", "Stage": "🎓", "Freelance": "💼",
    "Temps partiel": "⏰", "Alternance": "🔄",
}


# ══════════════════════════════════════════════════════════════════════════════
#  UTILITAIRES COMMUNS
# ══════════════════════════════════════════════════════════════════════════════

def _get_contract_icon(contract: str) -> str:
    for k, v in CONTRACT_ICONS.items():
        if k.lower() in contract.lower():
            return v
    return "📄"


def is_it_offer(job: dict) -> bool:
    """Vérifie si une offre appartient au domaine IT en utilisant des frontières de mots et des exclusions."""
    import re
    import unicodedata

    def normalize(text: str) -> str:
        if not text:
            return ""
        text = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')
        return text.lower()

    title = normalize(job.get("title", ""))
    industry = normalize(job.get("industry", ""))
    desc = normalize(job.get("description_full", ""))
    
    # 1. Check industry first if it is explicitly IT
    if any(kw in industry for kw in ["informatique", "telecom"]):
        return True
        
    # Explicitly non-IT industries
    non_it_industries = [
        "sante", "paramedical", "optique", "agriculture", "agro-alimentaire",
        "environnement", "recrutement", "ressources humaines", "commerce", "vente",
        "distribution", "architecture", "immobilier", "btp", "tourisme", "hotellerie",
        "restauration", "loisirs", "cosmetique", "parfumerie", "luxe", "comptabilite",
        "chimie", "biologie", "physique", "transport", "logistique", "automobile",
        "moteurs", "mecaniques", "textile", "habillement", "juridique", "droit"
    ]
    is_non_it_industry = any(ind in industry for ind in non_it_industries)
    
    title_words = set(re.findall(r'\b\w+\b', title))
    
    it_terms = [
        "developpeur", "developer", "dev", "informatique", "informaticien", "informaticienne",
        "logiciel", "software", "devops", "sysadmin", "system administrator", "cloud",
        "aws", "azure", "docker", "kubernetes", "cybersecurite", "securite informatique",
        "data scientist", "data engineer", "data analyst", "database admin",
        "administrateur systeme", "administrateur reseau", "administrateur reseaux",
        "admin systeme", "admin reseau", "admin reseaux", "architecte logiciel",
        "architecte cloud", "architecte it", "architecte systeme", "product owner",
        "scrum master", "qa engineer", "helpdesk", "help desk", "webmaster",
        "web designer", "webdesigner", "integrateur web", "consultant bi",
        "business intelligence", "power bi", "flutter", "kotlin", "swift",
        "symfony", "laravel", "prestashop", "react", "angular", "nodejs",
        "fullstack", "full stack", "frontend", "backend", "it"
    ]
    
    tech_terms = [
        "python", "java", "javascript", "php", "c++", "c#", "dotnet", "sql", "oracle", "mysql", "postgresql", "mongodb", "sap", "erp"
    ]
    
    def matches_any_term(terms, words_set, text):
        for term in terms:
            if " " in term:
                if term in text:
                    return True
            else:
                if term in words_set:
                    return True
        return False
        
    has_it_term = matches_any_term(it_terms, title_words, title)
    has_tech_term = matches_any_term(tech_terms, title_words, title)
    
    is_it_role = False
    
    it_adj = [
        "informatique", "logiciel", "software", "systemes", "reseaux", "telecom",
        "devops", "cloud", "data", "qa", "test", "decisionnel", "it", "web",
        "developpement", "bi", "secops"
    ]
    
    has_engineer = any(w in title_words for w in ["ingenieur", "ingenieure", "engineer"])
    has_technician = any(w in title_words for w in ["technicien", "technicienne", "technician"])
    has_manager = "chef de projet" in title or "project manager" in title or "consultant" in title
    has_stage = any(w in title_words for w in ["stage", "pfe", "stagiaire"])
    
    if has_engineer or has_technician or has_manager or has_stage:
        has_it_adj = any(adj in title_words for adj in it_adj) or any(adj in title for adj in it_adj if " " in adj)
        if has_it_adj or "informatique" in industry:
            is_it_role = True

    is_support = "helpdesk" in title_words or "help desk" in title or "support technique" in title or "support informatique" in title
    
    is_it = has_it_term or has_tech_term or is_it_role or is_support
    
    if is_it:
        if is_non_it_industry:
            strong_it = ["developpeur", "developer", "dev", "sysadmin", "system administrator", "administrateur systeme", "database", "architecte logiciel"]
            has_strong = any(w in title_words for w in strong_it) or any(w in title for w in strong_it if " " in w)
            if not has_strong:
                return False
                
        exclusion_words = [
            "civil", "mecanique", "electrique", "electronique", "agronome", "vente",
            "commercial", "comptable", "finance", "marketing", "ressources humaines",
            "rh", "production", "maintenance", "chimie", "biologie", "infirmier",
            "medecin", "pharmacien", "gardien", "chauffeur", "coursier", "couturiere",
            "machiniste", "aide", "patissier", "patissiere", "cuisinier", "serveur",
            "achat", "logistique", "textile", "habillement"
        ]
        
        has_exclusion = False
        for ex in exclusion_words:
            if " " in ex:
                if ex in title:
                    has_exclusion = True
                    break
            else:
                if ex in title_words:
                    has_exclusion = True
                    break
                    
        if has_exclusion:
            strong_override = ["developpeur", "developer", "logiciel", "software"]
            if not any(w in title_words for w in strong_override):
                return False
                
        return True
        
    return False


def filter_it_jobs(df: pd.DataFrame, max_jobs: int = 10) -> pd.DataFrame:
    """Filtre les offres IT depuis un DataFrame, retourne les N plus récentes."""
    if df is None or df.empty:
        return pd.DataFrame()
    mask  = df.apply(lambda row: is_it_offer(row.to_dict()), axis=1)
    it_df = df[mask].copy()
    if "scraped_at" in it_df.columns:
        it_df["scraped_at"] = pd.to_datetime(it_df["scraped_at"], errors="coerce")
        it_df = it_df.sort_values("scraped_at", ascending=False)
    return it_df.head(max_jobs)


def _smtp_send(subject: str, html_body: str, recipients: List[str]) -> tuple[bool, str]:
    """Envoie un email HTML à une liste de destinataires via SMTP Gmail."""
    errors = []
    sent_to = []
    try:
        context = ssl.create_default_context()
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls(context=context)
            server.login(SMTP_USER, SMTP_PASSWORD)
            for to_email in recipients:
                try:
                    msg = MIMEMultipart("alternative")
                    msg["From"]    = SMTP_USER
                    msg["To"]      = to_email
                    msg["Subject"] = subject
                    msg.attach(MIMEText(html_body, "html", "utf-8"))
                    server.sendmail(SMTP_USER, [to_email], msg.as_string())
                    sent_to.append(to_email)
                except Exception as e:
                    errors.append(f"{to_email}: {e}")
    except smtplib.SMTPAuthenticationError:
        return False, "❌ Erreur d'authentification SMTP. Vérifiez les identifiants Gmail."
    except Exception as e:
        return False, f"❌ Connexion SMTP échouée : {str(e)}"

    if sent_to:
        ok_msg = f"✅ Email envoyé à : **{', '.join(sent_to)}**"
        if errors:
            ok_msg += f"\n⚠️ Échecs : {'; '.join(errors)}"
        return True, ok_msg
    return False, f"❌ Aucun email envoyé. Erreurs : {'; '.join(errors)}"


# ══════════════════════════════════════════════════════════════════════════════
#  TEMPLATE : EMAIL DE SUCCÈS (Offres IT)
# ══════════════════════════════════════════════════════════════════════════════

def _build_job_card_html(idx: int, job: dict) -> str:
    """Génère la carte HTML premium d'une offre d'emploi."""
    title       = job.get("title")         or "Titre non précisé"
    company     = job.get("company")       or "Entreprise non précisée"
    location    = job.get("location")      or "Lieu non précisé"
    contract    = job.get("contract_type") or "Contrat non précisé"
    salary      = job.get("salary")        or ""
    date_pub    = job.get("date")          or ""
    source      = job.get("source")        or ""
    url         = job.get("url")           or "#"
    description = job.get("description_full") or ""
    industry    = job.get("industry")      or ""

    colors = SOURCE_COLORS.get(source, DEFAULT_COLOR)
    c_icon = _get_contract_icon(contract)

    desc_short = description[:280].strip()
    if len(description) > 280:
        desc_short += "…"

    salary_badge = (
        f'<span style="background:#dcfce7;color:#15803d;padding:4px 12px;'
        f'border-radius:20px;font-size:11px;font-weight:700;">💰 {salary}</span>'
    ) if salary else ""

    source_badge = (
        f'<span style="background:{colors["bg"]};color:#fff;padding:4px 12px;'
        f'border-radius:20px;font-size:11px;font-weight:700;">{source}</span>'
    ) if source else ""

    industry_badge = (
        f'<span style="background:{colors["light"]};color:{colors["text"]};'
        f'padding:4px 12px;border-radius:20px;font-size:11px;font-weight:600;">'
        f'🏷️ {industry}</span>'
    ) if industry else ""

    date_str = (
        f'<span style="color:#94a3b8;font-size:11px;">📅 {date_pub}</span>'
    ) if date_pub else ""

    desc_block = (
        f'<p style="color:#64748b;font-size:13px;line-height:1.7;margin:14px 0 0;'
        f'padding:12px 16px;background:#f8fafc;border-radius:8px;'
        f'border-left:3px solid {colors["bg"]};">{desc_short}</p>'
    ) if desc_short else ""

    return f"""
    <div style="background:#fff;border-radius:16px;margin-bottom:20px;
                overflow:hidden;box-shadow:0 4px 16px rgba(0,0,0,0.08);
                border:1px solid #e2e8f0;">
      <div style="height:4px;background:linear-gradient(90deg,{colors['bg']},{colors['bg']}88);"></div>
      <div style="padding:22px 26px 20px;">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;
                    flex-wrap:wrap;gap:8px;margin-bottom:12px;">
          <div style="display:flex;align-items:center;gap:6px;">
            <span style="background:{colors['bg']};color:#fff;width:26px;height:26px;
                         border-radius:50%;font-size:12px;font-weight:800;
                         display:inline-flex;align-items:center;justify-content:center;">{idx}</span>
            {date_str}
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            {source_badge} {salary_badge}
          </div>
        </div>
        <h3 style="margin:0 0 8px;font-size:17px;font-weight:800;color:#0f172a;line-height:1.3;">{title}</h3>
        <div style="display:flex;flex-wrap:wrap;gap:12px;margin-bottom:10px;font-size:13px;color:#475569;">
          <span>🏢 <strong style="color:#1e293b;">{company}</strong></span>
          <span>📍 {location}</span>
          <span>{c_icon} {contract}</span>
        </div>
        {f'<div style="margin-bottom:4px;">{industry_badge}</div>' if industry_badge else ""}
        {desc_block}
        <div style="margin-top:16px;">
          <a href="{url}" target="_blank"
             style="display:inline-block;padding:10px 24px;
                    background:linear-gradient(135deg,{colors['bg']},{colors['bg']}cc);
                    color:#fff;text-decoration:none;border-radius:10px;
                    font-size:13px;font-weight:700;
                    box-shadow:0 4px 12px {colors['bg']}44;">
            Voir l'offre complète &rarr;
          </a>
        </div>
      </div>
    </div>"""


def _build_success_html(it_jobs: pd.DataFrame, total_new: int,
                        total_dupes: int, sources_used: str) -> str:
    """Construit l'email HTML de succès avec les offres IT."""
    now_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
    nb_jobs = len(it_jobs)
    year    = datetime.now().year

    cards_html = ""
    for idx, (_, row) in enumerate(it_jobs.iterrows(), start=1):
        cards_html += _build_job_card_html(idx, row.to_dict())

    if not cards_html:
        cards_html = """
        <div style="text-align:center;padding:50px 20px;">
          <div style="font-size:48px;margin-bottom:12px;">🔍</div>
          <p style="font-size:16px;color:#94a3b8;margin:0;">
            Aucune offre IT disponible pour le moment.
          </p>
        </div>"""

    def pill(value, label, icon, color="#fff"):
        return f"""
        <div style="background:rgba(255,255,255,0.18);border-radius:14px;
                    padding:16px 22px;text-align:center;min-width:90px;">
          <div style="font-size:10px;opacity:0.75;text-transform:uppercase;
                      letter-spacing:0.8px;color:#fff;margin-bottom:4px;">{icon} {label}</div>
          <div style="font-size:28px;font-weight:900;color:#fff;line-height:1;">{value}</div>
        </div>"""

    pills = (
        pill(total_new,  "Nouvelles offres",        "🆕") +
        pill(nb_jobs,    "Offres IT sélectionnées", "💻") +
        pill(total_dupes,"Doublons ignorés",        "🔁")
    )

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1.0">
  <title>QuickHire — Nouvelles offres IT</title>
</head>
<body style="margin:0;padding:0;background:#eef2f7;
             font-family:'Segoe UI',Helvetica,Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0"
       style="background:#eef2f7;padding:40px 16px;">
  <tr><td align="center">
  <table width="640" cellpadding="0" cellspacing="0"
         style="max-width:640px;width:100%;border-radius:24px;overflow:hidden;
                box-shadow:0 12px 48px rgba(0,0,0,0.14);">

    <!-- HEADER SUCCESS -->
    <tr>
      <td style="background:linear-gradient(135deg,#4f46e5 0%,#7c3aed 45%,#0ea5e9 100%);
                 padding:44px 40px 36px;">
        <div style="display:flex;align-items:center;gap:14px;margin-bottom:28px;">
          <div style="width:52px;height:52px;background:rgba(255,255,255,0.2);
                      border-radius:14px;font-size:28px;text-align:center;
                      line-height:52px;">🚀</div>
          <div>
            <div style="color:#fff;font-size:24px;font-weight:900;letter-spacing:-0.5px;">
              QuickHire Intelligence
            </div>
            <div style="color:rgba(255,255,255,0.75);font-size:12px;margin-top:2px;">
              {sources_used} · Mise à jour le {now_str}
            </div>
          </div>
        </div>
        <div style="display:flex;gap:12px;flex-wrap:wrap;">{pills}</div>
      </td>
    </tr>

    <!-- BADGE SUCCÈS -->
    <tr>
      <td style="background:#fff;padding:24px 36px 8px;">
        <div style="display:inline-flex;align-items:center;gap:8px;
                    background:#f0fdf4;border:1px solid #86efac;
                    border-radius:10px;padding:10px 18px;margin-bottom:16px;">
          <span style="font-size:18px;">✅</span>
          <span style="color:#15803d;font-size:13px;font-weight:700;">
            Scraping terminé avec succès
          </span>
        </div>
        <p style="margin:0;color:#64748b;font-size:14px;line-height:1.7;">
          Bonjour,<br><br>
          La base de données <strong style="color:#4f46e5;">QuickHire</strong>
          vient d'être mise à jour.<br>
          Voici les <strong style="color:#0f172a;">{nb_jobs} dernières offres d'emploi
          du secteur IT</strong> identifiées automatiquement :
        </p>
      </td>
    </tr>

    <!-- SÉPARATEUR -->
    <tr>
      <td style="background:#fff;padding:16px 36px 4px;">
        <div style="height:1px;background:linear-gradient(90deg,#4f46e5,#7c3aed,#0ea5e9);
                    opacity:0.25;border-radius:2px;"></div>
      </td>
    </tr>

    <!-- OFFRES IT -->
    <tr>
      <td style="background:#f8fafc;padding:24px 28px 28px;">
        {cards_html}
      </td>
    </tr>

    <!-- FOOTER -->
    <tr>
      <td style="background:#fff;padding:20px 36px 28px;text-align:center;">
        <p style="color:#94a3b8;font-size:12px;margin:0 0 14px;">
          Vous recevez cet email car la table des offres a été mise à jour.
        </p>
        <div style="height:1px;background:#e2e8f0;margin-bottom:20px;"></div>
        <div style="font-size:11px;color:#cbd5e1;">
          📧 Envoyé automatiquement par
          <strong style="color:#7c3aed;">QuickHire Intelligence Dashboard</strong><br>
          Keejob &amp; TunisieTravail — Tunisie &copy; {year}
        </div>
      </td>
    </tr>
    <tr>
      <td style="background:linear-gradient(90deg,#4f46e5,#7c3aed,#0ea5e9);height:6px;"></td>
    </tr>
  </table>
  </td></tr>
</table>
</body>
</html>"""


# ══════════════════════════════════════════════════════════════════════════════
#  TEMPLATE : EMAIL D'ERREUR / EXCEPTION
# ══════════════════════════════════════════════════════════════════════════════

def _build_error_html(
    error_type: str,
    error_message: str,
    sources_attempted: str,
    traceback_str: str = "",
    context: dict = None,
) -> str:
    """Construit l'email HTML d'alerte d'erreur avec style rouge/orange."""
    now_str = datetime.now().strftime("%d/%m/%Y à %H:%M:%S")
    year    = datetime.now().year
    ctx     = context or {}

    # Bloc de contexte technique
    ctx_rows = ""
    for k, v in ctx.items():
        ctx_rows += f"""
        <tr>
          <td style="padding:8px 14px;font-size:12px;color:#64748b;
                     border-bottom:1px solid #f1f5f9;font-weight:600;
                     white-space:nowrap;width:140px;">{k}</td>
          <td style="padding:8px 14px;font-size:12px;color:#1e293b;
                     border-bottom:1px solid #f1f5f9;">{v}</td>
        </tr>"""

    # Bloc traceback
    tb_block = ""
    if traceback_str:
        tb_lines = traceback_str.strip().replace("<", "&lt;").replace(">", "&gt;")
        tb_block = f"""
        <div style="margin-top:20px;">
          <div style="font-size:12px;font-weight:700;color:#dc2626;
                      text-transform:uppercase;letter-spacing:0.5px;margin-bottom:8px;">
            🔍 Traceback complet
          </div>
          <pre style="background:#1e1e2e;color:#f8f8f2;padding:16px;
                      border-radius:10px;font-size:11px;line-height:1.6;
                      overflow-x:auto;white-space:pre-wrap;word-break:break-all;
                      border-left:4px solid #ef4444;margin:0;">{tb_lines}</pre>
        </div>"""

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1.0">
  <title>QuickHire — Alerte Erreur Scraping</title>
</head>
<body style="margin:0;padding:0;background:#fef2f2;
             font-family:'Segoe UI',Helvetica,Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0"
       style="background:#fef2f2;padding:40px 16px;">
  <tr><td align="center">
  <table width="640" cellpadding="0" cellspacing="0"
         style="max-width:640px;width:100%;border-radius:24px;overflow:hidden;
                box-shadow:0 12px 48px rgba(220,38,38,0.18);">

    <!-- HEADER ERREUR -->
    <tr>
      <td style="background:linear-gradient(135deg,#dc2626 0%,#b91c1c 40%,#7f1d1d 100%);
                 padding:44px 40px 36px;">
        <div style="display:flex;align-items:center;gap:14px;margin-bottom:24px;">
          <div style="width:56px;height:56px;background:rgba(255,255,255,0.15);
                      border-radius:14px;font-size:30px;text-align:center;
                      line-height:56px;border:2px solid rgba(255,255,255,0.25);">⚠️</div>
          <div>
            <div style="color:#fff;font-size:22px;font-weight:900;letter-spacing:-0.5px;">
              QuickHire — Alerte Critique
            </div>
            <div style="color:rgba(255,255,255,0.75);font-size:12px;margin-top:3px;">
              Erreur détectée le {now_str}
            </div>
          </div>
        </div>

        <!-- Type d'erreur -->
        <div style="background:rgba(255,255,255,0.12);border-radius:12px;
                    padding:16px 20px;border-left:4px solid rgba(255,255,255,0.5);">
          <div style="font-size:10px;color:rgba(255,255,255,0.6);text-transform:uppercase;
                      letter-spacing:1px;margin-bottom:6px;">Type d'erreur</div>
          <div style="font-size:18px;font-weight:800;color:#fff;">{error_type}</div>
        </div>
      </td>
    </tr>

    <!-- BODY -->
    <tr>
      <td style="background:#fff;padding:30px 36px;">

        <!-- Alerte principale -->
        <div style="background:#fef2f2;border:1px solid #fecaca;border-radius:12px;
                    padding:16px 20px;margin-bottom:24px;">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:8px;">
            <span style="font-size:20px;">🚨</span>
            <span style="font-size:14px;font-weight:800;color:#991b1b;">
              Le scraping a rencontré un problème
            </span>
          </div>
          <p style="margin:0;font-size:13px;color:#7f1d1d;line-height:1.6;">
            {error_message}
          </p>
        </div>

        <!-- Contexte technique -->
        {f'''<div style="margin-bottom:24px;">
          <div style="font-size:12px;font-weight:700;color:#64748b;
                      text-transform:uppercase;letter-spacing:0.5px;margin-bottom:10px;">
            📋 Contexte d'exécution
          </div>
          <table width="100%" cellpadding="0" cellspacing="0"
                 style="border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;">
            {ctx_rows}
          </table>
        </div>''' if ctx_rows else ""}

        <!-- Sources tentées -->
        <div style="background:#fff7ed;border:1px solid #fed7aa;border-radius:10px;
                    padding:14px 18px;margin-bottom:20px;">
          <span style="font-size:13px;color:#92400e;font-weight:600;">
            🔗 Sources tentées : <strong>{sources_attempted}</strong>
          </span>
        </div>

        <!-- Traceback -->
        {tb_block}

        <!-- Actions recommandées -->
        <div style="margin-top:24px;background:#f0f9ff;border:1px solid #bae6fd;
                    border-radius:12px;padding:18px 20px;">
          <div style="font-size:13px;font-weight:700;color:#0369a1;margin-bottom:10px;">
            🛠️ Actions recommandées
          </div>
          <ul style="margin:0;padding-left:18px;font-size:13px;color:#0c4a6e;line-height:1.8;">
            <li>Vérifier la connexion Internet</li>
            <li>Contrôler que les sites Keejob / TunisieTravail sont accessibles</li>
            <li>Réduire le nombre de pages ou augmenter le délai entre requêtes</li>
            <li>Relancer le scraping depuis le dashboard</li>
            <li>Consulter les logs d'exécution dans l'interface</li>
          </ul>
        </div>

      </td>
    </tr>

    <!-- FOOTER -->
    <tr>
      <td style="background:#fff;padding:16px 36px 28px;text-align:center;
                 border-top:1px solid #fee2e2;">
        <div style="font-size:11px;color:#cbd5e1;">
          🔔 Alerte automatique générée par
          <strong style="color:#dc2626;">QuickHire Intelligence Dashboard</strong><br>
          Keejob &amp; TunisieTravail — Tunisie &copy; {year}
        </div>
      </td>
    </tr>
    <!-- Bande rouge bas -->
    <tr>
      <td style="background:linear-gradient(90deg,#dc2626,#b91c1c,#7f1d1d);height:6px;"></td>
    </tr>

  </table>
  </td></tr>
</table>
</body>
</html>"""


# ══════════════════════════════════════════════════════════════════════════════
#  FONCTIONS PUBLIQUES
# ══════════════════════════════════════════════════════════════════════════════

def send_it_jobs_email(
    df: pd.DataFrame,
    total_new: int = 0,
    total_dupes: int = 0,
    to_email: str = DEFAULT_RECIPIENT,
    max_jobs: int = 10,
    sources_used: str = "Keejob & TunisieTravail",
    recipients: List[str] = None,
) -> tuple[bool, str]:
    """
    Filtre les offres IT et envoie l'email de succès aux destinataires.
    Retourne (success: bool, message: str).
    """
    targets = recipients or RECIPIENTS

    if df is None or df.empty:
        return False, "❌ Aucune donnée disponible pour l'envoi."

    it_jobs = filter_it_jobs(df, max_jobs=max_jobs)
    if it_jobs.empty:
        return False, "⚠️ Aucune offre IT trouvée dans les données."

    subject   = (
        f"🚀 QuickHire — {len(it_jobs)} nouvelles offres IT "
        f"({datetime.now().strftime('%d/%m/%Y')})"
    )
    html_body = _build_success_html(it_jobs, total_new, total_dupes, sources_used)

    return _smtp_send(subject, html_body, targets)


def send_error_email(
    error_type: str,
    error_message: str,
    sources_attempted: str = "Keejob & TunisieTravail",
    exception: Exception = None,
    context: dict = None,
    recipients: List[str] = None,
) -> tuple[bool, str]:
    """
    Envoie un email d'alerte d'erreur élégant aux destinataires.
    Retourne (success: bool, message: str).
    """
    targets = recipients or RECIPIENTS

    # Construire le traceback si exception fournie
    tb_str = ""
    if exception is not None:
        tb_str = traceback.format_exc()

    subject   = (
        f"🚨 QuickHire ALERTE — {error_type} "
        f"({datetime.now().strftime('%d/%m/%Y %H:%M')})"
    )
    html_body = _build_error_html(
        error_type        = error_type,
        error_message     = error_message,
        sources_attempted = sources_attempted,
        traceback_str     = tb_str,
        context           = context or {},
    )

    return _smtp_send(subject, html_body, targets)

# ══════════════════════════════════════════════════════════════════════════════
#  TEMPLATE : EMAIL DE STATUT (Succès global du scraping)
# ══════════════════════════════════════════════════════════════════════════════

def _build_status_html(sources_used: str, inserted: int, dups: int, elapsed_time: int) -> str:
    now_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
    year = datetime.now().year
    
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1.0">
  <title>QuickHire — Rapport de Scraping</title>
</head>
<body style="margin:0;padding:0;background:#f0fdf4;
             font-family:'Segoe UI',Helvetica,Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0"
       style="background:#f0fdf4;padding:40px 16px;">
  <tr><td align="center">
  <table width="640" cellpadding="0" cellspacing="0"
         style="max-width:640px;width:100%;border-radius:24px;overflow:hidden;
                box-shadow:0 12px 48px rgba(22,163,74,0.18);">

    <!-- HEADER STATUS -->
    <tr>
      <td style="background:linear-gradient(135deg,#16a34a 0%,#15803d 40%,#166534 100%);
                 padding:44px 40px 36px;">
        <div style="display:flex;align-items:center;gap:14px;margin-bottom:24px;">
          <div style="width:56px;height:56px;background:rgba(255,255,255,0.15);
                      border-radius:14px;font-size:30px;text-align:center;
                      line-height:56px;border:2px solid rgba(255,255,255,0.25);">✅</div>
          <div>
            <div style="color:#fff;font-size:22px;font-weight:900;letter-spacing:-0.5px;">
              QuickHire — Scraping Terminé
            </div>
            <div style="color:rgba(255,255,255,0.75);font-size:12px;margin-top:3px;">
              Rapport généré le {now_str}
            </div>
          </div>
        </div>

        <div style="background:rgba(255,255,255,0.12);border-radius:12px;
                    padding:16px 20px;border-left:4px solid rgba(255,255,255,0.5);">
          <div style="font-size:10px;color:rgba(255,255,255,0.6);text-transform:uppercase;
                      letter-spacing:1px;margin-bottom:6px;">Sources analysées</div>
          <div style="font-size:18px;font-weight:800;color:#fff;">{sources_used}</div>
        </div>
      </td>
    </tr>

    <!-- BODY -->
    <tr>
      <td style="background:#fff;padding:30px 36px;">

        <div style="margin-bottom:24px;">
          <div style="font-size:12px;font-weight:700;color:#64748b;
                      text-transform:uppercase;letter-spacing:0.5px;margin-bottom:10px;">
            📊 Résultats de l'opération
          </div>
          <table width="100%" cellpadding="0" cellspacing="0"
                 style="border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;">
            <tr>
              <td style="padding:12px 16px;border-bottom:1px solid #e2e8f0;background:#f8fafc;color:#475569;font-size:12px;width:140px;">Nouvelles offres ajoutées</td>
              <td style="padding:12px 16px;border-bottom:1px solid #e2e8f0;color:#16a34a;font-size:13px;font-weight:600;">{inserted}</td>
            </tr>
            <tr>
              <td style="padding:12px 16px;border-bottom:1px solid #e2e8f0;background:#f8fafc;color:#475569;font-size:12px;">Doublons ignorés (redondance)</td>
              <td style="padding:12px 16px;border-bottom:1px solid #e2e8f0;color:#ea580c;font-size:13px;font-weight:600;">{dups}</td>
            </tr>
            <tr>
              <td style="padding:12px 16px;background:#f8fafc;color:#475569;font-size:12px;">Durée d'exécution</td>
              <td style="padding:12px 16px;color:#0f172a;font-size:13px;font-weight:600;">{elapsed_time} secondes</td>
            </tr>
          </table>
        </div>
        
        <p style="font-size:13px;color:#475569;line-height:1.6;margin-top:20px;">
          Les nouvelles offres IT (s'il y en a) vous ont été envoyées dans un e-mail séparé contenant le détail complet de chaque annonce.
        </p>

      </td>
    </tr>

    <!-- FOOTER -->
    <tr>
      <td style="background:#fff;padding:16px 36px 28px;text-align:center;
                 border-top:1px solid #dcfce7;">
        <div style="font-size:11px;color:#cbd5e1;">
          🟢 Rapport automatique généré par
          <strong style="color:#16a34a;">QuickHire Intelligence Dashboard</strong><br>
          Keejob &amp; TunisieTravail — Tunisie &copy; {year}
        </div>
      </td>
    </tr>
    <tr>
      <td style="background:linear-gradient(90deg,#16a34a,#15803d,#166534);height:6px;"></td>
    </tr>

  </table>
  </td></tr>
</table>
</body>
</html>"""

def send_scrape_status_email(
    inserted: int,
    dups: int,
    sources_used: str,
    elapsed_time: int,
    recipients: List[str] = None
) -> tuple[bool, str]:
    """
    Envoie un email de statut récapitulatif du scraping.
    """
    targets = recipients or RECIPIENTS
    subject = f"✅ QuickHire — Scraping Terminé ({inserted} nouvelles offres)"
    html_body = _build_status_html(sources_used, inserted, dups, elapsed_time)
    return _smtp_send(subject, html_body, targets)
