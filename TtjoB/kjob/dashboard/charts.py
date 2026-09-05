import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

CHART_TEMPLATE = "plotly_dark"
COLOR_SEQUENCE = px.colors.qualitative.Pastel

def plot_contract_distribution(df: pd.DataFrame) -> go.Figure:
    """Camembert : Répartition par type de contrat"""
    if df.empty or "contract_type" not in df.columns:
        return go.Figure()
    
    counts = df["contract_type"].fillna("Non spécifié").value_counts().reset_index()
    counts.columns = ["Contrat", "Nombre"]
    
    fig = px.pie(
        counts, 
        names="Contrat", 
        values="Nombre", 
        title="Répartition par Type de Contrat",
        hole=0.4,
        color_discrete_sequence=COLOR_SEQUENCE,
        template=CHART_TEMPLATE
    )
    fig.update_traces(textposition='inside', textinfo='percent+label')
    fig.update_layout(margin=dict(t=50, b=20, l=20, r=20))
    return fig

def plot_top_sectors(df: pd.DataFrame, n=10) -> go.Figure:
    """Barres horizontales : Top secteurs"""
    if df.empty or "industry" not in df.columns:
        return go.Figure()
    
    counts = df["industry"].fillna("Non spécifié").value_counts().head(n).reset_index()
    counts.columns = ["Secteur", "Nombre"]
    
    fig = px.bar(
        counts, 
        y="Secteur", 
        x="Nombre", 
        orientation='h',
        title=f"Top {n} Secteurs d'Activité",
        color="Nombre",
        color_continuous_scale=px.colors.sequential.Purp,
        template=CHART_TEMPLATE
    )
    fig.update_layout(yaxis={'categoryorder':'total ascending'}, margin=dict(t=50, b=20, l=20, r=20))
    return fig

def plot_top_cities(df: pd.DataFrame, n=10) -> go.Figure:
    """Barres horizontales : Top villes"""
    if df.empty or "location" not in df.columns:
        return go.Figure()
        
    def clean_city(loc):
        if pd.isna(loc): return "Non spécifié"
        return str(loc).split(",")[0].strip()
        
    cities = df["location"].apply(clean_city).value_counts().head(n).reset_index()
    cities.columns = ["Ville", "Nombre"]
    
    fig = px.bar(
        cities, 
        y="Ville", 
        x="Nombre", 
        orientation='h',
        title=f"Top {n} Villes",
        color="Nombre",
        color_continuous_scale=px.colors.sequential.Teal,
        template=CHART_TEMPLATE
    )
    fig.update_layout(yaxis={'categoryorder':'total ascending'}, margin=dict(t=50, b=20, l=20, r=20))
    return fig

def plot_source_distribution(df: pd.DataFrame) -> go.Figure:
    """Camembert : Répartition par Source"""
    if df.empty or "source" not in df.columns:
        return go.Figure()
    
    counts = df["source"].fillna("Inconnu").value_counts().reset_index()
    counts.columns = ["Source", "Nombre"]
    
    # Custom colors for sources
    color_map = {"Keejob": "#3b82f6", "TunisieTravail": "#10b981", "Inconnu": "#64748b"}
    
    fig = px.pie(
        counts, 
        names="Source", 
        values="Nombre", 
        title="Répartition par Source",
        hole=0.5,
        color="Source",
        color_discrete_map=color_map,
        template=CHART_TEMPLATE
    )
    fig.update_traces(textposition='inside', textinfo='percent+label')
    fig.update_layout(margin=dict(t=50, b=20, l=20, r=20))
    return fig

def generate_kpi_markdown(df: pd.DataFrame) -> str:
    """Génère le HTML/Markdown pour les KPI cards"""
    if df.empty:
        return "<div style='text-align:center; padding: 20px;'>Aucune donnée disponible.</div>"
        
    total_offres = len(df)
    
    # % avec salaire
    has_salary = df["salary"].notna() & (df["salary"] != "") if "salary" in df.columns else pd.Series([False]*total_offres)
    pct_salary = (has_salary.sum() / total_offres * 100) if total_offres > 0 else 0
    
    # % CDI
    is_cdi = df["contract_type"].str.lower().str.contains("cdi", na=False) if "contract_type" in df.columns else pd.Series([False]*total_offres)
    pct_cdi = (is_cdi.sum() / total_offres * 100) if total_offres > 0 else 0
    
    # Top entreprise
    top_company = "N/A"
    if "company" in df.columns and not df["company"].dropna().empty:
        top_company = df["company"].value_counts().index[0]
        if len(top_company) > 15:
            top_company = top_company[:12] + "..."

    html = f"""
    <div style="display: flex; gap: 20px; flex-wrap: wrap; justify-content: center; margin-bottom: 20px;">
        <div class="kpi-card" style="flex: 1; min-width: 180px;">
            <div class="kpi-value">{total_offres}</div>
            <div class="kpi-label">Offres Totales</div>
        </div>
        <div class="kpi-card" style="flex: 1; min-width: 180px;">
            <div class="kpi-value">{pct_cdi:.1f}%</div>
            <div class="kpi-label">Proportion CDI</div>
        </div>
        <div class="kpi-card" style="flex: 1; min-width: 180px;">
            <div class="kpi-value">{pct_salary:.1f}%</div>
            <div class="kpi-label">Avec Salaire Indiqué</div>
        </div>
        <div class="kpi-card" style="flex: 1; min-width: 180px;">
            <div class="kpi-value">{top_company}</div>
            <div class="kpi-label">Top Recruteur</div>
        </div>
    </div>
    """
    return html
