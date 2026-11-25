CSS_PRINCIPAL = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');

    /* ── Design Tokens ─────────────────────────────── */
    :root {
        --bg-deep:    #f5f1eb;
        --bg-card:    rgba(255, 255, 255, 0.88);
        --bg-glass:   rgba(255, 255, 255, 0.72);
        --border:     rgba(117, 111, 105, 0.2);
        --border-glow:rgba(184, 107, 75, 0.45);
        --text-primary:   #242222;
        --text-secondary: #756f69;
        --text-muted:     #756f69;
        --accent:     #b86b4b;
        --accent-2:   #8a9275;
        --accent-3:   #9b5539;
        --gradient-hero: linear-gradient(135deg, #fffaf5 0%, #f5f1eb 52%, #e8eee1 100%);
        --gradient-accent: linear-gradient(135deg, #b86b4b, #9b5539, #8a9275);
        --shadow-card: 0 8px 32px rgba(36, 34, 34, 0.12);
        --shadow-glow: 0 0 40px rgba(184, 107, 75, 0.12);
        --radius-lg: 20px;
        --radius-md: 14px;
        --radius-sm: 10px;
    }

    [data-testid="stFileUploader"] button,
    [data-testid="stFileUploader"] input {
        position: relative;
        z-index: 2;
    }

    [data-testid="stFileUploader"] button {
        position: absolute !important;
        inset: 0 !important;
        width: 100% !important;
        height: 100% !important;
        min-height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
        opacity: 0 !important;
        cursor: pointer !important;
    }

    [data-testid="stFileUploader"] section > label {
        display: block !important;
        min-height: 0 !important;
        margin: 0 0 0.55rem !important;
        color: var(--text-primary) !important;
        font-size: 0.78rem !important;
        font-weight: 600 !important;
    }

    [data-testid="stFileUploader"] section > span {
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
        width: 100% !important;
    }

    [data-testid="stFileUploader"] section > div {
        width: 100% !important;
        text-align: center !important;
    }

    [data-testid="stFileUploader"] section > div > div {
        position: relative !important;
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        gap: 0.35rem !important;
        min-height: 6rem !important;
        width: 100% !important;
        margin: 0 auto !important;
        text-align: center !important;
    }

    [data-testid="stFileUploader"] section > div > div::before {
        content: "↑";
        color: var(--accent);
        font-size: 1.35rem;
        font-weight: 400;
        line-height: 1;
    }

    [data-testid="stFileUploader"] section > div > div::after {
        content: "Escolher uma imagem\A JPG ou PNG, até 200 MB";
        white-space: pre;
        color: var(--text-primary);
        font-size: 0.75rem;
        font-weight: 500;
        line-height: 1.7;
    }

    [data-testid="stFileUploader"] section > div > div > span,
    [data-testid="stFileUploader"] section > div > div > small {
        display: none !important;
    }

    [data-testid="stFileUploader"] button p {
        display: none !important;
        margin: 0 !important;
        padding: 0 !important;
    }

    [data-testid="stFileUploader"] button span {
        display: none !important;
    }

    [data-testid="stFileUploader"] button svg,
    [data-testid="stFileUploader"] button [data-testid="stIconMaterial"],
    [data-testid="stFileUploader"] button .material-symbols-rounded,
    [data-testid="stFileUploader"] button .material-icons {
        display: none !important;
    }

    /* ── Global ─────────────────────────────────────── */
    *, *::before, *::after {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    }

    [data-testid="stIconMaterial"],
    .material-symbols-rounded,
    .material-icons {
        font-family: 'Material Symbols Rounded', 'Material Icons', sans-serif !important;
    }

    .stApp {
        background: var(--bg-deep);
    }

    [data-testid="stHeader"] {
        background: rgba(245, 241, 235, 0.9);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        border-bottom: 1px solid var(--border);
    }

    [data-testid="stBaseButton-headerNoPadding"] [data-testid="stIconMaterial"] {
        display: inline-flex !important;
        align-items: center;
        justify-content: center;
        width: 1.25rem;
        height: 1.25rem;
        overflow: hidden;
        font-size: 0 !important;
    }

    [data-testid="stBaseButton-headerNoPadding"] [data-testid="stIconMaterial"]::after {
        color: var(--text-secondary);
        content: "‹";
        font-family: Arial, sans-serif !important;
        font-size: 1.45rem;
        line-height: 1;
    }

    /* ── Sidebar ────────────────────────────────────── */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #fffaf5 0%, #f5f1eb 100%);
        border-right: 1px solid var(--border);
    }

    [data-testid="stSidebar"] > div:first-child {
        margin: 0.75rem;
        padding: 1.15rem;
        border: 1px solid rgba(138,146,117,0.28);
        border-radius: var(--radius-lg);
        background: #f5f1eb;
        box-shadow: 0 8px 24px rgba(36,34,34,0.08);
    }

    [data-testid="stSidebar"]::before {
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 120px;
        background: linear-gradient(180deg, rgba(184,107,75,0.1), transparent);
        pointer-events: none;
    }

    [data-testid="stSidebar"] * {
        color: var(--text-primary) !important;
    }

    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2 {
        background: var(--gradient-accent);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        font-weight: 800;
        letter-spacing: -0.04em;
        font-size: 1.45rem;
    }

    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {
        color: var(--text-secondary) !important;
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.18em;
        text-transform: uppercase;
        margin-top: 0.5rem;
    }

    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {
        letter-spacing: 0.16em;
    }

    [data-testid="stSidebar"] hr {
        border-color: var(--border);
        margin: 1.2rem 0;
    }

    [data-testid="stSidebar"] [data-baseweb="select"] > div {
        background: rgba(255,255,255,0.78) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-sm) !important;
        transition: border-color 0.2s ease;
    }

    [data-testid="stSidebar"] [data-baseweb="select"] > div:hover {
        border-color: var(--border-glow) !important;
    }

    [data-testid="stSidebar"] [data-baseweb="radio"] label {
        color: var(--text-secondary) !important;
    }

    [data-testid="stSidebar"] .stCaption p {
        color: var(--text-muted) !important;
    }

    /* ── Espaçamento e estilo da Área Administrativa na base da Sidebar ── */
    .sidebar-admin-spacer {
        margin-top: clamp(3.5rem, 18vh, 9rem);
        border-top: 1px solid var(--border);
        margin-bottom: 0.85rem;
    }

    [data-testid="stSidebar"] [data-testid="stExpander"] {
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-sm) !important;
        background: rgba(255, 255, 255, 0.45) !important;
    }

    /* ── Hero Section ───────────────────────────────── */
    .hero {
        position: relative;
        overflow: hidden;
        padding: 3.8rem 3.5rem 3.4rem;
        margin: 0.5rem 0 2.2rem;
        border: 1px solid var(--border);
        border-radius: var(--radius-lg);
        color: white;
        background: var(--gradient-hero);
        box-shadow: var(--shadow-glow), var(--shadow-card);
    }

    .hero::before {
        content: "";
        position: absolute;
        top: -30%;
        right: -10%;
        width: 500px;
        height: 500px;
        border-radius: 50%;
        background: radial-gradient(circle, rgba(184,107,75,0.14) 0%, transparent 70%);
        pointer-events: none;
        animation: float-orb 8s ease-in-out infinite alternate;
    }

    .hero::after {
        content: "";
        position: absolute;
        bottom: -40%;
        left: -5%;
        width: 350px;
        height: 350px;
        border-radius: 50%;
        background: radial-gradient(circle, rgba(138,146,117,0.12) 0%, transparent 70%);
        pointer-events: none;
        animation: float-orb 10s ease-in-out 2s infinite alternate-reverse;
    }

    @keyframes float-orb {
        0%   { transform: translate(0, 0) scale(1); }
        100% { transform: translate(30px, -20px) scale(1.1); }
    }

    .hero-grid {
        position: absolute;
        inset: 0;
        background-image:
            linear-gradient(rgba(184,107,75,0.08) 1px, transparent 1px),
            linear-gradient(90deg, rgba(184,107,75,0.08) 1px, transparent 1px);
        background-size: 44px 44px;
        pointer-events: none;
        mask-image: radial-gradient(ellipse 60% 60% at 50% 50%, black, transparent);
        -webkit-mask-image: radial-gradient(ellipse 60% 60% at 50% 50%, black, transparent);
    }

    .hero-kicker {
        position: relative;
        z-index: 2;
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        margin: 0 0 1.2rem;
        padding: 0.4rem 0.9rem;
        border: 1px solid rgba(184,107,75,0.3);
        border-radius: 50px;
        background: rgba(184,107,75,0.1);
        color: var(--accent);
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.14em;
        text-transform: uppercase;
    }

    .hero-kicker::before {
        content: "";
        display: inline-block;
        width: 6px; height: 6px;
        border-radius: 50%;
        background: var(--accent);
        box-shadow: 0 0 8px var(--accent);
        animation: pulse-dot 2s ease-in-out infinite;
    }

    @keyframes pulse-dot {
        0%, 100% { opacity: 1; transform: scale(1); }
        50%      { opacity: 0.5; transform: scale(0.8); }
    }

    .hero h1 {
        position: relative;
        z-index: 2;
        margin: 0;
        max-width: 700px;
        font-size: clamp(2.4rem, 5vw, 4.5rem);
        font-weight: 850;
        line-height: 1.0;
        letter-spacing: -0.055em;
        color: var(--text-primary);
    }

    .hero h1 .gradient-text {
        background: var(--gradient-accent);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }

    .hero p.hero-desc {
        position: relative;
        z-index: 2;
        max-width: 550px;
        margin: 1.4rem 0 0;
        color: var(--text-secondary);
        font-size: 1.05rem;
        line-height: 1.7;
        font-weight: 400;
    }

    .hero-stats {
        position: relative;
        z-index: 2;
        display: flex;
        gap: 2rem;
        margin-top: 2rem;
        padding-top: 1.6rem;
        border-top: 1px solid rgba(184,107,75,0.18);
    }

    .hero-stat {
        display: flex;
        flex-direction: column;
        gap: 0.15rem;
    }

    .hero-stat-value {
        font-size: 1.5rem;
        font-weight: 800;
        letter-spacing: -0.03em;
        background: var(--gradient-accent);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }

    .hero-stat-label {
        font-size: 0.72rem;
        color: var(--text-muted);
        font-weight: 500;
        letter-spacing: 0.02em;
    }

    /* ── Workspace Label ────────────────────────────── */
    .workspace-label {
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        margin: 0 0 1.2rem;
        color: var(--text-muted);
        font-size: 0.68rem;
        font-weight: 700;
        letter-spacing: 0.18em;
        text-transform: uppercase;
    }

    .workspace-label::before {
        content: "";
        display: inline-block;
        width: 18px; height: 2px;
        background: var(--gradient-accent);
        border-radius: 2px;
    }

    /* ── Glass Panels ───────────────────────────────── */
    .panel {
        min-height: 100%;
        padding: 1.8rem;
        border: 1px solid var(--border);
        border-radius: var(--radius-lg);
        background: var(--bg-card);
        backdrop-filter: blur(20px);
        -webkit-backdrop-filter: blur(20px);
        box-shadow: var(--shadow-card);
        transition: border-color 0.3s ease;
    }

    .panel:hover {
        border-color: var(--border-glow);
    }

    .panel-title {
        margin: 0 0 0.25rem;
        color: var(--text-primary);
        font-size: 1.35rem;
        font-weight: 700;
        letter-spacing: -0.025em;
    }

    .panel-subtitle {
        margin: 0 0 1.4rem;
        color: var(--text-secondary);
        font-size: 0.88rem;
        line-height: 1.5;
        font-weight: 400;
    }

    /* ── Recommendation Cards ───────────────────────── */
    .recommendation-card {
        min-height: 100%;
        padding: 1.25rem;
        margin: 0 0.4rem 1rem;
        border: 1px solid var(--border);
        border-radius: var(--radius-md);
        background: rgba(255, 255, 255, 0.72);
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25);
        transition: transform 250ms cubic-bezier(0.22, 1, 0.36, 1),
                    box-shadow 250ms cubic-bezier(0.22, 1, 0.36, 1),
                    border-color 250ms ease;
    }

    .recommendation-card:hover {
        transform: translateY(-4px);
        box-shadow: 0 20px 40px rgba(0, 0, 0, 0.35), var(--shadow-glow);
        border-color: var(--border-glow);
    }

    .recommendation-panel {
        margin-bottom: 1.25rem;
    }

    .input-panel {
        margin-bottom: 1.25rem;
    }

    .feedback-panel {
        margin-bottom: 1.25rem;
    }

    .recommendation-card h3 {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        margin: 0 0 0.9rem;
        padding: 0.3rem 0.65rem;
        border-radius: 6px;
        font-size: 0.62rem;
        font-weight: 700;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: var(--accent);
        background: rgba(184,107,75,0.1);
        border: 1px solid rgba(184,107,75,0.18);
    }

    .recommendation-card strong {
        color: var(--text-primary);
        display: block;
        min-height: 2.8rem;
        line-height: 1.4;
        font-weight: 600;
        font-size: 0.95rem;
    }

    .recommendation-card .item-meta {
        margin: 0.5rem 0;
        color: var(--text-secondary);
        font-size: 0.82rem;
        font-weight: 400;
    }

    /* ── Metrics Badge ──────────────────────────────── */
    .metric {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        margin: 0.7rem 0 0.9rem;
        padding: 0.4rem 0.75rem;
        border-radius: 50px;
        font-size: 0.7rem;
        font-weight: 700;
        letter-spacing: 0.02em;
        background: rgba(184,107,75,0.1);
        color: var(--accent);
        border: 1px solid rgba(184,107,75,0.22);
    }

    .metric::before {
        content: "";
        width: 5px;
        height: 5px;
        border-radius: 50%;
        background: currentColor;
    }

    /* ── File Uploader ──────────────────────────────── */
    [data-testid="stFileUploader"] section {
        position: relative;
        z-index: 1;
        isolation: isolate;
        padding: 14px !important;
        border: 2px dashed rgba(184,107,75,0.3) !important;
        border-radius: var(--radius-md) !important;
        background: rgba(184,107,75,0.04) !important;
        transition: border-color 0.3s ease, background 0.3s ease;
    }

    [data-testid="stFileUploader"] section:hover {
        border-color: rgba(184,107,75,0.55) !important;
        background: rgba(184,107,75,0.08) !important;
    }

    /* ── Images ─────────────────────────────────────── */
    [data-testid="stImage"] img {
        border-radius: var(--radius-md);
        border: 1px solid var(--border);
        transition: transform 0.3s ease;
    }

    [data-testid="stImage"] img:hover {
        transform: scale(1.02);
    }

    /* ── Alert (Success) ────────────────────────────── */
    .stAlert {
        border-radius: var(--radius-sm) !important;
        border: 1px solid rgba(184,107,75,0.22) !important;
        background: rgba(184,107,75,0.08) !important;
    }

    /* ── Links ──────────────────────────────────────── */
    .stMarkdown a {
        color: var(--accent) !important;
        font-weight: 600;
        text-decoration: none;
        transition: color 0.2s ease;
        position: relative;
    }

    .stMarkdown a::after {
        content: "";
        position: absolute;
        bottom: -2px; left: 0;
        width: 0; height: 2px;
        background: var(--gradient-accent);
        border-radius: 2px;
        transition: width 0.3s ease;
    }

    .stMarkdown a:hover::after {
        width: 100%;
    }

    .stMarkdown a:hover {
        color: var(--accent-3) !important;
    }

    /* ── Buttons ────────────────────────────────────── */
    .stButton > button {
        border-radius: var(--radius-sm) !important;
        border: 1px solid var(--accent) !important;
        background: rgba(184,107,75,0.1) !important;
        color: var(--accent) !important;
        font-weight: 650;
        transition: all 250ms cubic-bezier(0.22, 1, 0.36, 1);
    }

    .stButton > button:hover {
        background: rgba(184,107,75,0.2) !important;
        border-color: var(--accent-3) !important;
        box-shadow: 0 0 24px rgba(184,107,75,0.18);
        transform: translateY(-1px);
    }

    [data-testid="stForm"] [data-testid="stFormSubmitButton"] > button {
        border: 1px solid var(--accent) !important;
        border-radius: var(--radius-sm) !important;
        background: var(--accent) !important;
        color: #ffffff !important;
        font-weight: 700 !important;
    }

    [data-testid="stForm"] [data-testid="stFormSubmitButton"] > button:hover {
        border-color: var(--accent-3) !important;
        background: var(--accent-3) !important;
        color: #ffffff !important;
    }

    [data-testid="stForm"] [data-testid="stRadio"] label {
        color: var(--accent) !important;
        font-size: 1.8rem !important;
    }

    [data-testid="stForm"] [data-testid="stRadio"] label > div:first-child {
        display: none !important;
    }

    [data-testid="InputInstructions"] {
        display: none !important;
    }

    [data-testid="stSidebar"] .stButton > button {
        width: 100%;
        border-color: var(--accent) !important;
        background: var(--accent) !important;
        color: #ffffff !important;
        font-weight: 700;
    }

    [data-testid="stSidebar"] .stButton > button:hover {
        background: var(--accent-3) !important;
        border-color: var(--accent-3) !important;
        color: #ffffff !important;
    }

    /* ── Spinner ────────────────────────────────────── */
    .stSpinner > div {
        border-top-color: var(--accent) !important;
    }

    /* ── Empty State ────────────────────────────────── */
    .empty-state {
        text-align: center;
        padding: 4rem 2rem;
        border: 1px solid var(--border);
        border-radius: var(--radius-lg);
        background: var(--bg-card);
        backdrop-filter: blur(20px);
        -webkit-backdrop-filter: blur(20px);
        box-shadow: var(--shadow-card);
    }

    .empty-state-icon {
        font-size: 3rem;
        margin-bottom: 1.2rem;
        display: block;
        animation: float-icon 3s ease-in-out infinite;
    }

    @keyframes float-icon {
        0%, 100% { transform: translateY(0); }
        50%      { transform: translateY(-8px); }
    }

    .empty-state .panel-title {
        font-size: 1.5rem;
        font-weight: 700;
    }

    .empty-state .panel-subtitle {
        max-width: 380px;
        margin-left: auto;
        margin-right: auto;
    }

    /* ── Scrollbar ──────────────────────────────────── */
    ::-webkit-scrollbar {
        width: 6px; height: 6px;
    }
    ::-webkit-scrollbar-track {
        background: transparent;
    }
    ::-webkit-scrollbar-thumb {
        background: rgba(184,107,75,0.2);
        border-radius: 3px;
    }
    ::-webkit-scrollbar-thumb:hover {
        background: rgba(184,107,75,0.4);
    }

    /* ── Embedded Images (base64) ─────────────────────── */
    .panel-img, .card-img {
        width: 100%;
        border-radius: var(--radius-md);
        border: 1px solid var(--border);
        object-fit: cover;
        transition: transform 0.3s ease, box-shadow 0.3s ease;
        margin-top: 0.5rem;
    }

    .panel-img:hover, .card-img:hover {
        transform: scale(1.02);
        box-shadow: 0 8px 24px rgba(0,0,0,0.3);
    }

    .panel-img {
        height: auto;
        object-fit: contain;
    }

    .card-img {
        border-radius: var(--radius-sm);
        margin: 0.8rem 0;
        aspect-ratio: 3/4;
    }

    /* ── Product Link ──────────────────────────────────── */
    .product-link {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        margin-top: 0.6rem;
        padding: 0.5rem 1rem;
        border-radius: 8px;
        background: rgba(184,107,75,0.1);
        border: 1px solid rgba(184,107,75,0.22);
        color: var(--accent) !important;
        font-size: 0.78rem;
        font-weight: 600;
        text-decoration: none !important;
        transition: all 0.25s ease;
    }

    .product-link:hover {
        background: rgba(184,107,75,0.2);
        border-color: var(--accent);
        transform: translateX(3px);
        color: var(--accent-3) !important;
    }

    /* ── Status Badge ──────────────────────────────────── */
    .status-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        padding: 0.45rem 0.9rem;
        border-radius: 50px;
        font-size: 0.76rem;
        font-weight: 600;
        margin-bottom: 1rem;
        background: rgba(138,146,117,0.12);
        border: 1px solid rgba(138,146,117,0.3);
        color: #68704f;
    }

    .status-badge::before {
        content: "";
        width: 7px; height: 7px;
        border-radius: 50%;
        background: #8a9275;
        box-shadow: 0 0 6px rgba(138,146,117,0.65);
    }

    .badge-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.55rem;
        margin-bottom: 1rem;
    }

    .badge-row .status-badge {
        margin: 0;
    }

    /* ── Mobile-only layout ─────────────────────────── */
    @media (max-width: 768px) {
        [data-testid="stHeader"] [data-testid="stIconMaterial"] {
            font-family: Arial, sans-serif !important;
            font-size: 0 !important;
        }

        [data-testid="stHeader"] [data-testid="stIconMaterial"]::after {
            content: "☰";
            color: var(--text-secondary);
            font-family: Arial, sans-serif !important;
            font-size: 1.25rem;
            line-height: 1;
        }

        [data-testid="stMainBlockContainer"] .block-container,
        .block-container {
            width: 100%;
            max-width: 100%;
            padding: 1rem 0.85rem 2rem;
        }

        .hero {
            padding: 2rem 1.25rem 1.75rem;
            margin: 0 0 1.25rem;
            border-radius: var(--radius-md);
        }

        .hero h1 {
            font-size: clamp(2.1rem, 11vw, 3.2rem);
        }

        .hero p.hero-desc {
            margin-top: 1rem;
            font-size: 0.92rem;
            line-height: 1.55;
        }

        .hero-stats {
            flex-wrap: wrap;
            gap: 1rem 1.5rem;
            margin-top: 1.4rem;
            padding-top: 1.1rem;
        }

        .hero-stat-value {
            font-size: 1.15rem;
        }

        .hero-stat-label {
            font-size: 0.66rem;
        }

        .panel {
            padding: 1.15rem;
            border-radius: var(--radius-md);
        }

        .panel-title {
            font-size: 1.15rem;
        }

        .panel-subtitle {
            margin-bottom: 1rem;
            font-size: 0.82rem;
        }

        .recommendation-card {
            min-height: 0;
            height: auto;
            padding: 1rem;
            margin: 0 0 1rem;
            overflow: hidden;
        }

        .recommendation-card .card-img {
            display: block;
            width: 100%;
            max-height: 22rem;
            object-fit: contain;
        }

        [data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
            align-items: stretch !important;
            gap: 1rem !important;
        }

        [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            width: 100% !important;
            min-width: 100% !important;
            flex: 1 1 100% !important;
            padding: 0 !important;
        }

        .status-badge {
            max-width: 100%;
            margin-right: 0.35rem;
            padding: 0.4rem 0.7rem;
            font-size: 0.68rem;
            white-space: normal;
        }

        [data-testid="stSidebar"] {
            width: min(94vw, 30rem);
        }

        [data-testid="stSidebar"] [data-testid="stFileUploader"] section {
            padding: 0.8rem;
        }
    }

    @media (max-width: 480px) {
        .hero-kicker {
            max-width: 100%;
            font-size: 0.58rem;
            letter-spacing: 0.1em;
        }

        .workspace-label {
            margin-bottom: 0.8rem;
        }

        .panel-img {
            max-height: 20rem;
            object-fit: contain;
        }

        .product-link {
            width: 100%;
            justify-content: center;
        }
    }

    footer { visibility: hidden; }
</style>
"""

HERO_HTML = """
<section class="hero">
    <div class="hero-grid"></div>
    <span class="hero-kicker">Outfit IA · Curadoria visual inteligente</span>
    <h1>Vista sua melhor<br><span class="gradient-text">versão.</span></h1>
    <p class="hero-desc">Descubra combinações precisas a partir de uma única peça. Uma experiência de curadoria visual potencializada por inteligência artificial, feita para o seu estilo.</p>
    <div class="hero-stats">
        <div class="hero-stat">
            <span class="hero-stat-value">CLIP</span>
            <span class="hero-stat-label">Modelo de visão</span>
        </div>
        <div class="hero-stat">
            <span class="hero-stat-value">Tempo real</span>
            <span class="hero-stat-label">Recomendações instantâneas</span>
        </div>
        <div class="hero-stat">
            <span class="hero-stat-value">Vetorial</span>
            <span class="hero-stat-label">Busca semântica</span>
        </div>
    </div>
</section>
"""
