import gradio as gr

def get_theme():
    """Retourne le thème personnalisé Gradio (100% Dark, aucun blanc)."""
    return gr.themes.Soft(
        primary_hue="blue",
        secondary_hue="indigo",
        neutral_hue="slate",
        font=[gr.themes.GoogleFont("Inter"), "ui-sans-serif", "system-ui", "sans-serif"],
        font_mono=[gr.themes.GoogleFont("Fira Code"), "ui-monospace", "monospace"]
    ).set(
        # --- Fonds Principaux ---
        body_background_fill="*neutral_950",
        body_background_fill_dark="*neutral_950",
        background_fill_primary="*neutral_900",
        background_fill_primary_dark="*neutral_900",
        background_fill_secondary="*neutral_800",
        background_fill_secondary_dark="*neutral_800",
        
        # --- Textes ---
        body_text_color="*neutral_300",
        body_text_color_dark="*neutral_300",
        body_text_color_subdued="*neutral_400",
        body_text_color_subdued_dark="*neutral_400",
        
        # --- Conteneurs / Blocks ---
        block_background_fill="*neutral_900",
        block_background_fill_dark="*neutral_900",
        block_border_width="1px",
        block_border_color="*neutral_800",
        block_border_color_dark="*neutral_800",
        block_label_background_fill="*neutral_800",
        block_label_background_fill_dark="*neutral_800",
        block_label_text_color="*neutral_300",
        block_label_text_color_dark="*neutral_300",
        panel_background_fill="*neutral_800",
        panel_background_fill_dark="*neutral_800",
        
        # --- Formulaires & Inputs (Textbox, Slider, Dropdown...) ---
        input_background_fill="*neutral_800",
        input_background_fill_dark="*neutral_800",
        input_background_fill_focus="*neutral_700",
        input_background_fill_focus_dark="*neutral_700",
        input_border_color="*neutral_700",
        input_border_color_dark="*neutral_700",
        input_border_color_focus="*primary_500",
        input_border_color_focus_dark="*primary_500",
        
        # --- Boutons ---
        button_primary_background_fill="*primary_700",
        button_primary_background_fill_dark="*primary_700",
        button_primary_background_fill_hover="*primary_600",
        button_primary_background_fill_hover_dark="*primary_600",
        button_primary_text_color="*neutral_200",
        button_primary_text_color_dark="*neutral_200",
        
        button_secondary_background_fill="*neutral_800",
        button_secondary_background_fill_dark="*neutral_800",
        button_secondary_background_fill_hover="*neutral_700",
        button_secondary_background_fill_hover_dark="*neutral_700",
        button_secondary_text_color="*neutral_300",
        button_secondary_text_color_dark="*neutral_300",
        
        button_cancel_background_fill="*neutral_800",
        button_cancel_background_fill_dark="*neutral_800",
        button_cancel_background_fill_hover="*neutral_700",
        button_cancel_background_fill_hover_dark="*neutral_700",
        button_cancel_text_color="*neutral_300",
        button_cancel_text_color_dark="*neutral_300",
        
        # --- Éléments spécifiques ---
        checkbox_background_color="*neutral_800",
        checkbox_background_color_dark="*neutral_800",
        slider_color="*primary_500",
        slider_color_dark="*primary_500",
    )

CSS = """
.gradio-container {
    font-family: 'Inter', sans-serif !important;
}

/* Forcer le mode sombre globalement */
body {
    background-color: var(--neutral-950) !important;
    color: var(--neutral-300) !important;
}

/* Corriger les zones de texte et labels qui pourraient rester blancs */
textarea, input[type="text"], input[type="number"], select {
    background-color: var(--neutral-800) !important;
    color: var(--neutral-300) !important;
    border-color: var(--neutral-700) !important;
}
textarea:focus, input[type="text"]:focus, input[type="number"]:focus, select:focus {
    background-color: var(--neutral-700) !important;
    border-color: var(--primary-500) !important;
}

/* KPI Cards */
.kpi-card {
    background: linear-gradient(145deg, rgba(30, 41, 59, 0.7), rgba(15, 23, 42, 0.9));
    border-radius: 16px;
    padding: 24px;
    text-align: center;
    border: 1px solid rgba(255, 255, 255, 0.05);
    box-shadow: 0 10px 30px -10px rgba(0, 0, 0, 0.5);
    backdrop-filter: blur(10px);
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}
.kpi-card:hover {
    transform: translateY(-5px) scale(1.02);
    border-color: rgba(99, 102, 241, 0.3);
    box-shadow: 0 20px 40px -10px rgba(99, 102, 241, 0.2);
}
.kpi-value {
    font-size: 2.8em;
    font-weight: 800;
    background: linear-gradient(135deg, #818cf8, #a78bfa);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 8px;
}
.kpi-label {
    font-size: 0.9em;
    color: var(--neutral-400);
    text-transform: uppercase;
    letter-spacing: 1.5px;
    font-weight: 600;
}

/* View Détails */
.detail-view {
    background: var(--neutral-900) !important;
    color: var(--neutral-300) !important;
    padding: 24px;
    border-radius: 12px;
    border: 1px solid var(--neutral-800) !important;
    margin-top: 15px;
}

/* Badges Source */
.source-badge-keejob {
    background-color: rgba(59, 130, 246, 0.15) !important;
    color: #60a5fa !important;
    padding: 4px 10px;
    border-radius: 12px;
    font-size: 0.8em;
    font-weight: bold;
    border: 1px solid rgba(59, 130, 246, 0.3) !important;
}
.source-badge-tunisietravail {
    background-color: rgba(16, 185, 129, 0.15) !important;
    color: #34d399 !important;
    padding: 4px 10px;
    border-radius: 12px;
    font-size: 0.8em;
    font-weight: bold;
    border: 1px solid rgba(16, 185, 129, 0.3) !important;
}

/* Table / Dataframe fixes for dark mode */
.gradio-container table {
    color: var(--neutral-300) !important;
    background-color: var(--neutral-900) !important;
    border-color: var(--neutral-800) !important;
}
.gradio-container table th {
    background-color: var(--neutral-950) !important;
    color: var(--primary-400) !important;
    border-color: var(--neutral-800) !important;
}
.gradio-container table tr:nth-child(even) td, 
.gradio-container table tr:nth-child(even) th {
    background-color: var(--neutral-800) !important;
}
.gradio-container table tr:nth-child(odd) td, 
.gradio-container table tr:nth-child(odd) th {
    background-color: var(--neutral-900) !important;
}
.gradio-container table td {
    color: var(--neutral-300) !important;
    border-color: var(--neutral-800) !important;
}
/* Ensure links in the table are visible */
.gradio-container table td a {
    color: var(--primary-400) !important;
    text-decoration: underline !important;
}

/* Correction spécifique pour certains boutons stop */
button.stop, button.cancel {
    background-color: var(--neutral-800) !important;
    color: var(--neutral-300) !important;
    border: 1px solid var(--neutral-700) !important;
}
button.stop:hover, button.cancel:hover {
    background-color: #7f1d1d !important; /* dark red on hover for stop */
    color: #fca5a5 !important;
}

/* Radio buttons & choices */
.gr-box, .gr-check-radio {
    background-color: var(--neutral-800) !important;
    border-color: var(--neutral-700) !important;
}
"""
