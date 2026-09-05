import os
import time
import json
from datetime import datetime
import gradio as gr
import pandas as pd

from scraper.core import KeejobScraper
from scraper.tunisietravail_core import TunisieTravailScraper
from scraper.exporter import to_dataframe, to_csv, to_json, to_excel
from scraper.database import save_jobs, load_all_jobs_df
from scraper.mailer import send_it_jobs_email, send_error_email, DEFAULT_RECIPIENT, RECIPIENTS
from dashboard.theme import get_theme, CSS
from dashboard.charts import (
    plot_contract_distribution,
    plot_top_sectors,
    plot_top_cities,
    plot_source_distribution,
    generate_kpi_markdown,
)

def create_app():
    # Instantiate scrapers
    scrapers = {
        "Keejob": KeejobScraper(),
        "TunisieTravail": TunisieTravailScraper()
    }

    with gr.Blocks(title="QuickHire Intelligence Dashboard") as app:

        df_state = gr.State(pd.DataFrame())
        displayed_df_state = gr.State(pd.DataFrame())

        gr.Markdown(
            """
            # 🚀 QuickHire Intelligence Dashboard
            Plateforme unifiée d'extraction et d'analyse des offres d'emploi (Keejob & TunisieTravail)
            """
        )

        with gr.Tabs():

            # ──────────────────────────────────────────
            # ONGLET 1 : SCRAPING
            # ──────────────────────────────────────────
            with gr.Tab("Lancer le Scraping"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### ⚙️ Paramètres d'extraction")
                        source_radio = gr.Radio(
                            choices=["Keejob", "TunisieTravail", "Les deux"],
                            value="Les deux",
                            label="Source des données",
                        )
                        date_input = gr.Textbox(
                            label="📅 Date cible (optionnel)",
                            placeholder="JJ/MM/AAAA — ex: 23/04/2026",
                            info="Laisser vide pour scraper toutes les dates",
                        )
                        pages_slider = gr.Slider(
                            minimum=1, maximum=50, value=3, step=1,
                            label="📄 Nombre de pages par source (~10-15 offres/page)",
                        )
                        mode_radio = gr.Radio(
                            choices=["Rapide (Listing)", "Complet (Détails)"],
                            value="Complet (Détails)",
                            label="🔍 Mode d'extraction",
                        )
                        delay_slider = gr.Slider(
                            minimum=0.1, maximum=2.0, value=0.5, step=0.1,
                            label="⏱️ Délai entre requêtes (sec)",
                        )
                        with gr.Row():
                            start_btn = gr.Button("▶ Lancer", variant="primary")
                            stop_btn  = gr.Button("⏹ Arrêter", variant="stop")

                    with gr.Column(scale=2):
                        gr.Markdown("### 📡 Suivi en temps réel")
                        log_output  = gr.Textbox(label="Logs d'exécution", lines=18, max_lines=18)
                        summary_md  = gr.Markdown("")

            # ──────────────────────────────────────────
            # ONGLET 2 : ANALYSE
            # ──────────────────────────────────────────
            with gr.Tab("📊 Résultats & Analyse"):
                kpi_html = gr.HTML()

                with gr.Row():
                    with gr.Column(scale=3):
                        gr.Markdown("### 📋 Données extraites")
                        with gr.Row():
                            search_input    = gr.Textbox(placeholder="Rechercher (titre, entreprise...)", show_label=False)
                            filter_source   = gr.Dropdown(choices=["Toutes"], value="Toutes", label="Source")
                            filter_contract = gr.Dropdown(choices=["Tous"],    value="Tous",    label="Contrat")
                            filter_city     = gr.Dropdown(choices=["Toutes"],  value="Toutes",  label="Ville")
                            
                        data_table  = gr.Dataframe(interactive=False, wrap=False, datatype="markdown")
                        counter_md  = gr.Markdown("*0 offres*")
                        
                        gr.Markdown("### 🔎 Détails de l'offre sélectionnée")
                        detail_view = gr.Markdown(
                            "👈 *Cliquez sur une ligne du tableau ci-dessus pour afficher la description complète ici.*",
                            elem_classes="detail-view"
                        )
                        
                        with gr.Row():
                            export_csv_btn   = gr.DownloadButton("📥 Exporter CSV")
                            export_json_btn  = gr.DownloadButton("📥 Exporter JSON")
                            export_excel_btn = gr.DownloadButton("📥 Exporter Excel")

                    with gr.Column(scale=2):
                        gr.Markdown("### 📈 Visualisations")
                        chart_sources   = gr.Plot()
                        chart_contracts = gr.Plot()
                        chart_sectors   = gr.Plot()
                        chart_cities    = gr.Plot()

            # ──────────────────────────────────────────
            # ONGLET 3 : IMPORT
            # ──────────────────────────────────────────
            with gr.Tab("📁 Importer des données"):
                gr.Markdown("Chargez un fichier JSON ou CSV issu d'un scraping précédent.")
                upload_file = gr.File(
                    label="Fichier JSON ou CSV",
                    file_types=[".json", ".csv"],
                )

            # ──────────────────────────────────────────
            # ONGLET 4 : NOTIFICATION EMAIL
            # ──────────────────────────────────────────
            with gr.Tab("📧 Notifications Email"):
                gr.Markdown("""
                ### 📧 Système de Notifications & Alertes Email
                Envoi automatique après chaque scraping : **succès** (offres IT) et **erreurs** (alertes critiques).
                """)
                with gr.Row():
                    with gr.Column(scale=2):
                        max_jobs_slider = gr.Slider(
                            minimum=1, maximum=20, value=10, step=1,
                            label="Nombre max d'offres IT à inclure",
                        )
                        send_email_btn = gr.Button(
                            "📤 Envoyer les offres IT maintenant",
                            variant="primary",
                        )
                        # Champ caché pour compatibilité (non utilisé dans multi-envoi)
                        email_recipient = gr.Textbox(
                            label="📮 Destinataire supplémentaire (optionnel)",
                            value="",
                            placeholder="autre@gmail.com",
                            info="Les emails sont envoyés aux 2 destinataires configurés ci-dessous.",
                        )
                    with gr.Column(scale=3):
                        email_status_md = gr.Markdown("""
                        > 💡 **Auto-envoi activé** : Emails envoyés automatiquement après chaque scraping.
                        """)
                        gr.HTML("""
                        <div style="background:#f0fdf4;border:1px solid #86efac;border-radius:12px;
                                    padding:20px;margin-top:12px;">
                            <h4 style="color:#16a34a;margin:0 0 12px;">✅ Configuration SMTP active</h4>
                            <p style="color:#15803d;font-size:13px;margin:0;">
                                📤 Expéditeur : <strong>ayied.ayied2003@gmail.com</strong>
                            </p>
                            <p style="color:#15803d;font-size:13px;margin:6px 0 0;">
                                🖥️ Serveur : <strong>smtp.gmail.com:587</strong>
                            </p>
                            <hr style="border:none;border-top:1px solid #86efac;margin:12px 0;">
                            <p style="color:#166534;font-size:12px;font-weight:700;margin:0 0 6px;">📮 Destinataires :</p>
                            <p style="color:#15803d;font-size:13px;margin:2px 0;">
                                ✉️ <strong>abdelkarim.mars@gmail.com</strong>
                            </p>
                            <p style="color:#15803d;font-size:13px;margin:2px 0;">
                                ✉️ <strong>aayed8815@gmail.com</strong>
                            </p>
                            <hr style="border:none;border-top:1px solid #86efac;margin:12px 0;">
                            <p style="color:#166534;font-size:12px;font-weight:700;margin:0 0 6px;">📬 Emails envoyés :</p>
                            <p style="color:#15803d;font-size:13px;margin:2px 0;">
                                🟢 <strong>Succès</strong> — Offres IT avec design premium
                            </p>
                            <p style="color:#dc2626;font-size:13px;margin:2px 0;">
                                🔴 <strong>Erreur</strong> — Alerte critique avec traceback
                            </p>
                        </div>
                        """)

            # ──────────────────────────────────────────
            # ONGLET 5 : LES 20 DERNIÈRES OFFRES
            # ──────────────────────────────────────────
            with gr.Tab("🆕 Dernières Offres"):
                gr.Markdown("### 🆕 Les 20 dernières offres insérées dans la base de données")
                latest_jobs_table = gr.Dataframe(
                    headers=["Titre", "Entreprise", "Lieu", "Date", "Contrat", "Source"],
                    interactive=False,
                    wrap=True,
                )
                refresh_latest_btn = gr.Button("🔄 Actualiser les dernières offres", variant="secondary")

        # ──────────────────────────────────────────────
        # CALLBACKS
        # ──────────────────────────────────────────────

        def run_scraping(source_val, date_val, pages_val, mode_val, delay_val, progress=gr.Progress()):
            detail_mode = mode_val == "Complet (Détails)"
            logs = []
            all_jobs = []
            start_time = datetime.now()

            # Sources sélectionnées
            selected_sources = ["Keejob", "TunisieTravail"] if source_val == "Les deux" else [source_val]
            sources_label = " & ".join(selected_sources)

            def prog_callback(current, total, msg):
                logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")
                try:
                    progress((current, total), desc=msg)
                except Exception:
                    pass

            # ── Contexte pour les emails d'erreur ────────────────────────────
            exec_context = {
                "Sources"       : sources_label,
                "Mode"          : mode_val,
                "Pages"         : int(pages_val),
                "Date cible"    : date_val.strip() if date_val and date_val.strip() else "Toutes",
                "Délai (sec)"   : delay_val,
                "Heure de début": start_time.strftime("%H:%M:%S"),
            }

            # ── Scraping avec gestion d'exceptions par source ─────────────────
            source_errors = []
            for src in selected_sources:
                scraper = scrapers[src]
                scraper.delay = delay_val
                logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] === Démarrage {src} ===")
                try:
                    jobs = scraper.scrape(
                        pages=int(pages_val),
                        date_filter=date_val.strip() if date_val and date_val.strip() else None,
                        detail_mode=detail_mode,
                        on_progress=prog_callback,
                    )
                    all_jobs.extend(jobs)
                    logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {src} : {len(jobs)} offres récupérées.")
                except Exception as e:
                    err_msg = f"Erreur lors du scraping de {src} : {str(e)}"
                    logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] ❌ {err_msg}")
                    source_errors.append((src, e, err_msg))
                    # Email d'erreur pour cette source
                    send_error_email(
                        error_type        = f"Erreur Scraper — {src}",
                        error_message     = err_msg,
                        sources_attempted = src,
                        exception         = e,
                        context           = {**exec_context, "Source en échec": src},
                    )

            # ── Cas : aucun job récupéré du tout ─────────────────────────────
            if len(all_jobs) == 0 and not source_errors:
                elapsed = (datetime.now() - start_time).seconds
                warn_msg = (
                    f"Le scraping s'est terminé sans récupérer aucune offre. "
                    f"Durée : {elapsed}s. Vérifiez les paramètres (pages, date, source)."
                )
                logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ {warn_msg}")
                send_error_email(
                    error_type        = "Aucune offre récupérée",
                    error_message     = warn_msg,
                    sources_attempted = sources_label,
                    context           = {**exec_context, "Offres trouvées": 0, "Durée (sec)": elapsed},
                )
                df = load_all_jobs_df()
                log_text = "\n".join(logs)
                return df, log_text, "⚠️ Aucune offre récupérée.", 0, 0

            # ── Sauvegarde en base de données ─────────────────────────────────
            try:
                inserted, dups, dup_logs = save_jobs(all_jobs)
                for dlog in dup_logs:
                    logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {dlog}")
                logs.append(
                    f"[{datetime.now().strftime('%H:%M:%S')}] "
                    f"Enregistrement : {inserted} offres insérées, {dups} doublons ignorés."
                )
            except Exception as e:
                err_msg = f"Erreur lors de la sauvegarde en base de données : {str(e)}"
                logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] ❌ {err_msg}")
                send_error_email(
                    error_type        = "Erreur Base de Données",
                    error_message     = err_msg,
                    sources_attempted = sources_label,
                    exception         = e,
                    context           = {**exec_context, "Offres à insérer": len(all_jobs)},
                )
                df = load_all_jobs_df()
                log_text = "\n".join(logs)
                return df, log_text, f"❌ Erreur BDD : {str(e)}", 0, 0

            # ── Chargement DataFrame à jour ───────────────────────────────────
            df = load_all_jobs_df()

            # ── Archivage fichiers physiques ──────────────────────────────────
            if all_jobs:
                try:
                    os.makedirs("data", exist_ok=True)
                    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                    to_csv(all_jobs,   f"data/latest_unified_{ts}.csv")
                    to_json(all_jobs,  f"data/latest_unified_{ts}.json")
                    to_excel(all_jobs, f"data/latest_unified_{ts}.xlsx")
                except Exception as e:
                    logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ Archivage fichier échoué : {e}")

            log_text = "\n".join(logs)
            if dups > 0:
                summary = f"**Terminé !** {inserted} nouvelles offres ajoutées ({dups} doublons ignorés)."
            else:
                summary = f"**Terminé !** {inserted} nouvelles offres ajoutées à la base de données."

            # ── Envoi des 2 emails automatiques (Statut + Offres IT) ─────────────────
            elapsed = (datetime.now() - start_time).seconds
            email_msgs = []
            
            # 1. Email de Statut Global
            from scraper.mailer import send_scrape_status_email
            try:
                ok_s, msg_s = send_scrape_status_email(
                    inserted=inserted,
                    dups=dups,
                    sources_used=sources_label,
                    elapsed_time=elapsed,
                    recipients=RECIPIENTS
                )
                email_msgs.append(msg_s)
                logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] 📧 {msg_s}")
            except Exception as e:
                logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ Erreur email statut : {e}")

            # 2. Email des offres IT (seulement s'il y a de nouvelles offres)
            if inserted > 0:
                try:
                    ok_i, msg_i = send_it_jobs_email(
                        df, total_new=inserted, total_dupes=dups,
                        max_jobs=10, sources_used=sources_label, recipients=RECIPIENTS
                    )
                    email_msgs.append(msg_i)
                    logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] 📧 {msg_i}")
                except Exception as e:
                    logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ Erreur email IT : {e}")

            log_text = "\n".join(logs)
            final_email_status = "\n\n".join(email_msgs) if email_msgs else "ℹ️ Aucun email envoyé."

            return df, log_text, summary, inserted, dups, sources_label, final_email_status

        def stop_scraping():
            for s in scrapers.values():
                s.stop()
            return "Interruption demandée..."

        def format_for_display(df):
            if df is None or (hasattr(df, 'empty') and df.empty):
                return pd.DataFrame()
            display_df = df.copy()
            cols = {
                "title": "Titre",
                "company": "Entreprise",
                "location": "Lieu",
                "contract_type": "Contrat",
                "salary": "Salaire",
                "date": "Date",
                "source": "Source",
                "url": "Lien"
            }
            existing_cols = {k: v for k, v in cols.items() if k in display_df.columns}
            display_df = display_df[list(existing_cols.keys())].rename(columns=existing_cols)
            
            if "Lien" in display_df.columns:
                display_df["Lien"] = display_df["Lien"].apply(lambda x: f"[Consulter]({x})" if pd.notna(x) and x else "")
            
            if "Source" in display_df.columns:
                # Add badges for sources using HTML
                def format_source(s):
                    if not pd.notna(s): return s
                    s_str = str(s)
                    if s_str == "Keejob":
                        return f'<span class="source-badge-keejob">Keejob</span>'
                    elif s_str == "TunisieTravail":
                        return f'<span class="source-badge-tunisietravail">TunisieTravail</span>'
                    return s_str
                # Using markdown for HTML rendering in gradio dataframe
                display_df["Source"] = display_df["Source"].apply(format_source)
                
            return display_df.fillna("")

        def update_dashboard(df):
            if df is None or (hasattr(df, 'empty') and df.empty):
                empty = pd.DataFrame()
                return (
                    "<p style='text-align:center;padding:20px'>Aucune donnée disponible</p>",
                    empty, "*0 offres*",
                    gr.update(choices=["Toutes"], value="Toutes"),
                    gr.update(choices=["Tous"],   value="Tous"),
                    gr.update(choices=["Toutes"], value="Toutes"),
                    gr.update(), gr.update(), gr.update(), gr.update(), empty,
                )

            html = generate_kpi_markdown(df)
            
            sources = ["Toutes"] + sorted([str(v) for v in df.get("source", pd.Series(["Inconnu"])).dropna().unique()])
            contracts = ["Tous"] + sorted([str(v) for v in df.get("contract_type", pd.Series()).dropna().unique()])
            cities_raw = df.get("location", pd.Series()).dropna()
            clean_cities = sorted(list(set([str(c).split(",")[0].strip() for c in cities_raw])))
            cities = ["Toutes"] + clean_cities

            c_src = plot_source_distribution(df)
            c1 = plot_contract_distribution(df)
            c2 = plot_top_sectors(df)
            c3 = plot_top_cities(df)

            return (
                html, format_for_display(df), f"*{len(df)} offres totales*",
                gr.update(choices=sources, value="Toutes"),
                gr.update(choices=contracts, value="Tous"),
                gr.update(choices=cities,    value="Toutes"),
                c_src, c1, c2, c3, df
            )

        def filter_data(df, search, source, contract, city):
            if df is None or (hasattr(df, 'empty') and df.empty):
                return pd.DataFrame(), "*0 offres*"
            res = df.copy()
            if search and search.strip():
                s = search.lower()
                mask = res.astype(str).apply(lambda col: col.str.lower().str.contains(s, na=False)).any(axis=1)
                res = res[mask]
            if source and source != "Toutes":
                if "source" in res.columns:
                    res = res[res["source"] == source]
            if contract and contract != "Tous":
                if "contract_type" in res.columns:
                    res = res[res["contract_type"] == contract]
            if city and city != "Toutes":
                if "location" in res.columns:
                    res = res[res["location"].astype(str).str.contains(city, na=False)]
            return format_for_display(res), f"*{len(res)} offres affichées sur {len(df)}*", res

        def handle_upload(file_obj):
            if file_obj is None:
                return load_all_jobs_df()
            try:
                path = file_obj if isinstance(file_obj, str) else file_obj.name
                if path.endswith(".csv"):
                    imported_df = pd.read_csv(path)
                elif path.endswith(".json"):
                    imported_df = pd.read_json(path)
                else:
                    return load_all_jobs_df()
                
                # Sauvegarder les données importées dans la base de données SQLite avec dédoublonnement
                if not imported_df.empty:
                    jobs_list = imported_df.to_dict(orient="records")
                    inserted, dups, dup_logs = save_jobs(jobs_list)
                    print(f"Import terminé : {inserted} offres insérées, {dups} doublons ignorés.")
                    # Déclenchement email automatique sur mise à jour (upload)
                    df_new = load_all_jobs_df()
                    
                    # 1. Email de Statut Global
                    from scraper.mailer import send_scrape_status_email
                    send_scrape_status_email(
                        inserted=inserted,
                        dups=dups,
                        sources_used="Import Fichier",
                        elapsed_time=0,
                        recipients=RECIPIENTS
                    )
                    
                    # 2. Email des offres IT (s'il y a des insertions)
                    if inserted > 0:
                        send_it_jobs_email(
                            df_new,
                            total_new=inserted,
                            total_dupes=dups,
                            max_jobs=10,
                            sources_used="Import Fichier",
                            recipients=RECIPIENTS,
                        )
            except Exception as e:
                print(f"Erreur import: {e}")
                send_error_email(
                    error_type="Erreur Import Fichier",
                    error_message=f"Échec de l'import : {str(e)}",
                    sources_attempted="Fichier",
                    exception=e,
                    context={"Action": "Import manuel", "Fichier": getattr(file_obj, "name", str(file_obj))}
                )
            return load_all_jobs_df()

        def make_export_csv(df):
            if df is None or (hasattr(df, 'empty') and df.empty): return None
            os.makedirs("data", exist_ok=True)
            p = f"data/export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            df.to_csv(p, index=False, encoding="utf-8-sig")
            return p

        def make_export_json(df):
            if df is None or (hasattr(df, 'empty') and df.empty): return None
            os.makedirs("data", exist_ok=True)
            p = f"data/export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            df.to_json(p, orient="records", force_ascii=False, indent=2)
            return p

        def make_export_excel(df):
            if df is None or (hasattr(df, 'empty') and df.empty): return None
            os.makedirs("data", exist_ok=True)
            p = f"data/export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            df.to_excel(p, index=False, engine="openpyxl")
            return p

        _dashboard_outputs = [
            kpi_html, data_table, counter_md,
            filter_source, filter_contract, filter_city,
            chart_sources, chart_contracts, chart_sectors, chart_cities,
            displayed_df_state
        ]

        # Scraping — outputs étendus pour inserted_state, dupes_state, sources_state
        inserted_state = gr.State(0)
        dupes_state    = gr.State(0)
        sources_state  = gr.State("Keejob & TunisieTravail")

        start_btn.click(
            fn=run_scraping,
            inputs=[source_radio, date_input, pages_slider, mode_radio, delay_slider],
            outputs=[df_state, log_output, summary_md, inserted_state, dupes_state, sources_state, email_status_md],
        ).then(
            fn=update_dashboard,
            inputs=[df_state],
            outputs=_dashboard_outputs,
        )
        stop_btn.click(fn=stop_scraping, outputs=[summary_md])

        # Filtres
        for trigger in [search_input, filter_source, filter_contract, filter_city]:
            trigger.change(
                fn=filter_data,
                inputs=[df_state, search_input, filter_source, filter_contract, filter_city],
                outputs=[data_table, counter_md, displayed_df_state],
            )

        def display_details(evt: gr.SelectData, filtered_df):
            if filtered_df is None or filtered_df.empty:
                return ""
            try:
                row_idx = evt.index[0]
                row = filtered_df.iloc[row_idx]
                
                def clean_val(val, default="Non précisé"):
                    if pd.isna(val) or str(val).strip() == "" or str(val).lower() == "nan":
                        return default
                    return str(val).strip()

                title = clean_val(row.get("title"), "Offre sans titre")
                company = clean_val(row.get("company"), "Non précisé")
                location = clean_val(row.get("location"), "Non précisé")
                date_val = clean_val(row.get("date"), "Non précisé")
                contract = clean_val(row.get("contract_type"), "Non précisé")
                salary = clean_val(row.get("salary"), "Non précisé")
                src = clean_val(row.get("source"), "Inconnu")
                url = clean_val(row.get("url"), "#")
                desc = clean_val(row.get("description_full"), "Aucune description disponible.")
                
                md = f"## {title}\n"
                md += f"**🏢 Entreprise:** {company} | **📍 Lieu:** {location} | **📅 Date:** {date_val}\n\n"
                md += f"**📄 Contrat:** {contract} | **💰 Salaire:** {salary} | **🔗 Source:** {src}\n\n"
                
                industry = clean_val(row.get("industry"), "")
                if industry and industry != "Non précisé":
                    md += f"**🏷️ Secteur/Catégorie:** {industry}\n\n"
                    
                md += f"---\n\n### Description Complète\n\n{desc}\n\n"
                md += f"---\n[🔗 Voir l'offre originale sur {src}]({url})"
                return md
            except Exception as e:
                return f"Erreur lors de l'affichage des détails: {e}"

        data_table.select(
            fn=display_details,
            inputs=[displayed_df_state],
            outputs=[detail_view]
        )

        # Upload
        upload_file.upload(
            fn=handle_upload,
            inputs=[upload_file],
            outputs=[df_state],
        ).then(
            fn=update_dashboard,
            inputs=[df_state],
            outputs=_dashboard_outputs,
        )

        # Exports
        export_csv_btn.click(fn=make_export_csv,   inputs=[df_state], outputs=[export_csv_btn])
        export_json_btn.click(fn=make_export_json,  inputs=[df_state], outputs=[export_json_btn])
        export_excel_btn.click(fn=make_export_excel, inputs=[df_state], outputs=[export_excel_btn])

        # Bouton envoi email manuel
        def do_send_email(df, max_j):
            if df is None or (hasattr(df, "empty") and df.empty):
                return "❌ Aucune donnée chargée. Lancez d'abord un scraping."
            ok, msg = send_it_jobs_email(
                df,
                total_new=len(df),
                total_dupes=0,
                max_jobs=int(max_j),
                sources_used="Keejob & TunisieTravail",
                recipients=RECIPIENTS,
            )
            return msg

        send_email_btn.click(
            fn=do_send_email,
            inputs=[df_state, max_jobs_slider],
            outputs=[email_status_md],
        )

        # ──────────────────────────────────────────────
        # NOUVEL ONGLET : Dernières offres
        # ──────────────────────────────────────────────
        def get_latest_20_jobs(df):
            if df is None or (hasattr(df, 'empty') and df.empty):
                return pd.DataFrame(columns=["Titre", "Entreprise", "Lieu", "Date", "Contrat", "Source"])
            # Inverser et prendre les 20 premiers (les plus récents en bas dans la BDD)
            recent_df = df.iloc[::-1].head(20).copy()
            
            # Assurer la présence des colonnes
            col_map = {
                "title": "Titre",
                "company": "Entreprise",
                "location": "Lieu",
                "date": "Date",
                "contract_type": "Contrat",
                "source": "Source"
            }
            for eng_col in col_map.keys():
                if eng_col not in recent_df.columns:
                    recent_df[eng_col] = "N/A"
            
            recent_df = recent_df[list(col_map.keys())]
            recent_df.rename(columns=col_map, inplace=True)
            return recent_df

        df_state.change(
            fn=get_latest_20_jobs,
            inputs=[df_state],
            outputs=[latest_jobs_table]
        )

        refresh_latest_btn.click(
            fn=lambda: load_all_jobs_df(),
            outputs=[df_state]
        )

        # Chargement initial des données depuis la base de données SQLite au démarrage de l'application
        app.load(
            fn=load_all_jobs_df,
            outputs=[df_state]
        ).then(
            fn=update_dashboard,
            inputs=[df_state],
            outputs=_dashboard_outputs
        )

    # En Gradio 6.0, theme et CSS doivent être passés ici
    app.theme = get_theme()
    app.css = CSS
    return app
