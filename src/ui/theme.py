import streamlit as st

CSS_TEMA = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Plus+Jakarta+Sans:wght@600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    color: #102A43;
}

h1, h2, h3, h4, .pagina-titulo, .login-titulo, .fluxo-titulo {
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif !important;
    letter-spacing: -0.02em;
    color: #102A43;
}

.stApp {
    background-color: #F7FAFC;
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1220px;
}

section[data-testid="stSidebar"] {
    background-color: #102A43;
    border-right: 1px solid #1E3A5F;
}

section[data-testid="stSidebar"] * {
    color: #E6EEF5;
}

section[data-testid="stSidebar"] hr {
    border-color: rgba(255, 255, 255, 0.14);
    margin: 1rem 0;
}

section[data-testid="stSidebar"] div[role="radiogroup"] {
    gap: 0.25rem;
}

section[data-testid="stSidebar"] div[role="radiogroup"] label {
    padding: 0.55rem 0.8rem;
    border-radius: 8px;
    transition: background-color 0.15s ease;
    cursor: pointer;
}

section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
    background-color: rgba(255, 255, 255, 0.08);
}

section[data-testid="stSidebar"] div[role="radiogroup"] label[data-checked="true"],
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
    background-color: #0D6E6E;
    font-weight: 600;
}

section[data-testid="stSidebar"] button {
    background-color: transparent !important;
    border: 1px solid rgba(255, 255, 255, 0.28) !important;
    color: #F0F4F8 !important;
    border-radius: 8px !important;
}

section[data-testid="stSidebar"] button:hover {
    background-color: rgba(255, 255, 255, 0.1) !important;
    border-color: rgba(255, 255, 255, 0.5) !important;
}

.sidebar-marca {
    padding: 0.25rem 0 0.75rem 0;
}

.sidebar-marca-sigla {
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #5EEAD4 !important;
    margin-bottom: 0.2rem;
}

.sidebar-marca-nome {
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 1.15rem;
    font-weight: 700;
    color: #FFFFFF !important;
    line-height: 1.25;
}

.sidebar-user-card {
    background-color: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 10px;
    padding: 0.75rem 0.85rem;
    margin-top: 0.4rem;
}

.sidebar-user-nome {
    font-weight: 600;
    font-size: 0.9rem;
    color: #FFFFFF !important;
    margin-bottom: 0.15rem;
}

.sidebar-user-email {
    font-size: 0.76rem;
    color: #BCCCDC !important;
    word-break: break-all;
    margin-bottom: 0.5rem;
}

.perfil-badge {
    display: inline-block;
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    padding: 0.18rem 0.55rem;
    border-radius: 999px;
    background-color: rgba(94, 234, 212, 0.16);
    color: #99F6E4 !important;
    border: 1px solid rgba(94, 234, 212, 0.35);
}

.pagina-cabecalho {
    border-bottom: 1px solid #D9E2EC;
    padding-bottom: 1rem;
    margin-bottom: 1.5rem;
}

.pagina-kicker {
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: #0D6E6E;
    margin-bottom: 0.25rem;
}

.pagina-titulo {
    font-size: 1.85rem;
    font-weight: 700;
    color: #102A43;
    margin: 0;
    line-height: 1.2;
}

.pagina-subtitulo {
    font-size: 0.95rem;
    color: #486581;
    margin-top: 0.35rem;
    margin-bottom: 0;
}

div[data-testid="stMetric"] {
    background-color: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-top: 3px solid #0D6E6E;
    border-radius: 10px;
    padding: 0.95rem 1.1rem;
    box-shadow: 0 1px 3px rgba(16, 42, 67, 0.05);
}

div[data-testid="stMetricLabel"] {
    font-size: 0.8rem;
    font-weight: 500;
    color: #486581;
}

div[data-testid="stMetricValue"] {
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 1.45rem;
    font-weight: 700;
    color: #102A43;
    font-variant-numeric: tabular-nums;
}

div[data-testid="stForm"] {
    background-color: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 10px;
    padding: 1.25rem;
    box-shadow: 0 1px 2px rgba(16, 42, 67, 0.04);
}

div[data-testid="stExpander"] {
    background-color: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 10px;
    overflow: hidden;
}

div[data-testid="stDataFrame"] {
    background-color: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 10px;
    overflow: hidden;
}

button[data-baseweb="tab"] {
    font-family: 'Inter', sans-serif;
    font-weight: 500;
    color: #486581;
    padding-bottom: 0.65rem;
}

button[data-baseweb="tab"][aria-selected="true"] {
    color: #0D6E6E !important;
    font-weight: 600;
}

.stButton > button,
.stDownloadButton > button,
div[data-testid="stFormSubmitButton"] > button {
    border-radius: 8px;
    font-weight: 500;
    padding: 0.45rem 1rem;
    transition: all 0.15s ease;
}

.stButton > button[kind="primary"],
div[data-testid="stFormSubmitButton"] > button[kind="primary"] {
    background-color: #0D6E6E;
    border-color: #0D6E6E;
    color: #FFFFFF;
}

.stButton > button[kind="primary"]:hover,
div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {
    background-color: #095252;
    border-color: #095252;
}

.fluxo-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(270px, 1fr));
    gap: 1rem;
    margin-top: 0.75rem;
    margin-bottom: 1.5rem;
}

.fluxo-card {
    background-color: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 10px;
    padding: 1.1rem 1.2rem;
    box-shadow: 0 1px 3px rgba(16, 42, 67, 0.04);
}

.fluxo-numero {
    display: inline-block;
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 0.72rem;
    font-weight: 700;
    color: #0D6E6E;
    background-color: #E6F4F1;
    border-radius: 6px;
    padding: 0.15rem 0.45rem;
    margin-bottom: 0.55rem;
}

.fluxo-titulo {
    font-size: 1rem;
    font-weight: 700;
    color: #102A43;
    margin-bottom: 0.35rem;
}

.fluxo-texto {
    font-size: 0.88rem;
    color: #486581;
    line-height: 1.45;
    margin: 0;
}

.modulos-lista {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-top: 0.5rem;
}

.modulo-pill {
    font-size: 0.82rem;
    font-weight: 500;
    color: #0D6E6E;
    background-color: #E6F4F1;
    border: 1px solid #B2DFDB;
    border-radius: 999px;
    padding: 0.3rem 0.8rem;
}

.login-card {
    background-color: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-top: 4px solid #0D6E6E;
    border-radius: 12px;
    padding: 2rem 2rem 1.4rem 2rem;
    margin-top: 3rem;
    margin-bottom: 1rem;
    box-shadow: 0 6px 20px rgba(16, 42, 67, 0.08);
}

.login-kicker {
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #0D6E6E;
    margin-bottom: 0.35rem;
}

.login-titulo {
    font-size: 1.55rem;
    font-weight: 700;
    color: #102A43;
    margin: 0 0 0.5rem 0;
}

.login-texto {
    font-size: 0.92rem;
    color: #486581;
    line-height: 1.5;
    margin: 0;
}
</style>
"""


def aplicar_tema() -> None:
    st.markdown(CSS_TEMA, unsafe_allow_html=True)
