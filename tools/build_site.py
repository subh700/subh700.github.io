#!/usr/bin/env python3
"""Apply the shared design to every page and regenerate site data.

    python tools/build_site.py

Idempotent: shared blocks live between <!--sx:NAME--> ... <!--/sx:NAME-->
markers, so running it again only refreshes them. On first run it swaps
each legacy page's own <nav> and <footer> for the shared ones.

Generates: assets/site-data.js (search index), the model-library cards in
models.html, the family counts on index.html, sitemap.xml and robots.txt.
Standard library only.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://subh700.github.io"
SKIP = {"index1.html"}  # old copy of the previous homepage, left untouched
NEW_PAGES = {"index.html", "research.html", "models.html", "learn.html", "multi-view.html", "404.html"}

FAMILIES = {
    "classical": ("Classical & statistical", "Linear, smoothing and state-space models with decades of theory behind them."),
    "ml": ("Machine learning", "Tree ensembles, kernels and regularised regressions on engineered lag features."),
    "deep": ("Deep learning", "Recurrent, convolutional and probabilistic neural forecasters."),
    "transformer": ("Transformers", "Attention-based architectures built for long horizons."),
    "hybrid": ("Hybrids & ensembles", "Pair a linear or decomposition model with a learner for the residuals."),
}
MODELS = {
    # page: (family, tags)
    "AR.html": ("classical", ["Linear", "Univariate"]),
    "MA.html": ("classical", ["Linear", "Univariate"]),
    "ARIMA.html": ("classical", ["Linear", "Differencing"]),
    "SARIMAX.html": ("classical", ["Seasonal", "Exogenous"]),
    "ETS.html": ("classical", ["Smoothing", "Seasonal"]),
    "holt_winters.html": ("classical", ["Smoothing", "Seasonal"]),
    "var.html": ("classical", ["Multivariate", "Linear"]),
    "kalman_filter.html": ("classical", ["State space", "Online"]),
    "arima_garch.html": ("classical", ["Volatility", "Finance"]),
    "Prophet.html": ("classical", ["Seasonal", "Holidays"]),
    "svr.html": ("ml", ["Kernel"]),
    "random_forest.html": ("ml", ["Trees", "Bagging"]),
    "xgboost.html": ("ml", ["Trees", "Boosting"]),
    "lightgbm.html": ("ml", ["Trees", "Boosting"]),
    "gradient_boosting_regressor.html": ("ml", ["Trees", "Boosting"]),
    "elastic_net.html": ("ml", ["Linear", "Regularised"]),
    "stacking_ensemble.html": ("ml", ["Ensemble"]),
    "LSTM.html": ("deep", ["Recurrent"]),
    "gru.html": ("deep", ["Recurrent"]),
    "biLSTM.html": ("deep", ["Recurrent", "Bidirectional"]),
    "biGRU.html": ("deep", ["Recurrent", "Bidirectional"]),
    "tcn.html": ("deep", ["Convolutional"]),
    "wavenet.html": ("deep", ["Convolutional", "Dilated"]),
    "deepar.html": ("deep", ["Probabilistic", "Recurrent"]),
    "n_beats.html": ("deep", ["Interpretable", "MLP"]),
    "dssm.html": ("deep", ["State space", "Probabilistic"]),
    "transformer.html": ("transformer", ["Attention"]),
    "informer.html": ("transformer", ["Long horizon", "Sparse attention"]),
    "autoformer.html": ("transformer", ["Long horizon", "Decomposition"]),
    "fedformer.html": ("transformer", ["Long horizon", "Frequency"]),
    "patchtst.html": ("transformer", ["Long horizon", "Patching"]),
    "tft.html": ("transformer", ["Interpretable", "Multi-horizon"]),
    "arima_lstm.html": ("hybrid", ["Residual modelling"]),
    "arima_transformer.html": ("hybrid", ["Residual modelling"]),
    "prophet_lstm.html": ("hybrid", ["Decomposition", "Residual modelling"]),
    "prophet_xgboost.html": ("hybrid", ["Decomposition", "Residual modelling"]),
    "wavenet_rnn_hybrid.html": ("hybrid", ["Convolutional", "Recurrent"]),
    "neural_prophet.html": ("hybrid", ["Seasonal", "Neural"]),
}
NAMES = {  # short display names (page headings are long)
    "AR.html": "AR", "MA.html": "MA", "ARIMA.html": "ARIMA", "SARIMAX.html": "SARIMAX", "ETS.html": "ETS",
    "holt_winters.html": "Holt-Winters", "var.html": "VAR", "kalman_filter.html": "Kalman Filter",
    "arima_garch.html": "ARIMA-GARCH", "Prophet.html": "Prophet", "svr.html": "SVR", "random_forest.html": "Random Forest",
    "xgboost.html": "XGBoost", "lightgbm.html": "LightGBM", "gradient_boosting_regressor.html": "Gradient Boosting",
    "elastic_net.html": "Elastic Net", "stacking_ensemble.html": "Stacking Ensemble", "LSTM.html": "LSTM", "gru.html": "GRU",
    "biLSTM.html": "BiLSTM", "biGRU.html": "BiGRU", "tcn.html": "TCN", "wavenet.html": "WaveNet", "deepar.html": "DeepAR",
    "n_beats.html": "N-BEATS", "dssm.html": "Deep State Space (DSSM)", "transformer.html": "Transformer",
    "informer.html": "Informer", "autoformer.html": "Autoformer", "fedformer.html": "FEDformer", "patchtst.html": "PatchTST",
    "tft.html": "Temporal Fusion Transformer", "arima_lstm.html": "ARIMA-LSTM", "arima_transformer.html": "ARIMA-Transformer",
    "prophet_lstm.html": "Prophet-LSTM", "prophet_xgboost.html": "Prophet-XGBoost", "wavenet_rnn_hybrid.html": "WaveNet-RNN",
    "neural_prophet.html": "NeuralProphet",
}
SHOWCASE = {  # representative models shown on the homepage family cards
    "classical": ["ARIMA", "SARIMAX", "ETS", "Prophet"],
    "ml": ["XGBoost", "LightGBM", "Random Forest", "SVR"],
    "deep": ["LSTM", "GRU", "TCN", "N-BEATS"],
    "transformer": ["Transformer", "Informer", "PatchTST", "Temporal Fusion Transformer"],
    "hybrid": ["ARIMA-LSTM", "Prophet-XGBoost", "NeuralProphet", "WaveNet-RNN"],
}
GUIDES = {
    "Concepts.html": ("Guide", "Core ideas: stationarity, seasonality, decomposition, metrics."),
    "time-series-plots.html": ("Guide", "The plots every analysis needs, with code."),
    "forecast-simulator.html": ("Tool", "Try models on sample or uploaded data and tune them live."),
    "comparison.html": ("Tool", "Compare models side by side across accuracy, cost and data needs."),
    "ai-recommender-assistant.html": ("Tool", "Answer a few questions and get model suggestions."),
}

ICONS = {
    "search": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    "moon": '<svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>',
    "sun": '<svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
    "github": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 .5a11.5 11.5 0 0 0-3.6 22.4c.6.1.8-.3.8-.6v-2c-3.2.7-3.9-1.4-3.9-1.4-.5-1.3-1.3-1.7-1.3-1.7-1-.7.1-.7.1-.7 1.2.1 1.8 1.2 1.8 1.2 1 1.8 2.8 1.3 3.5 1 .1-.8.4-1.3.7-1.6-2.6-.3-5.3-1.3-5.3-5.7 0-1.3.5-2.3 1.2-3.1-.1-.3-.5-1.5.1-3.1 0 0 1-.3 3.2 1.2a11 11 0 0 1 5.8 0c2.2-1.5 3.2-1.2 3.2-1.2.6 1.6.2 2.8.1 3.1.8.8 1.2 1.9 1.2 3.1 0 4.4-2.7 5.4-5.3 5.7.4.4.8 1.1.8 2.2v3.3c0 .3.2.7.8.6A11.5 11.5 0 0 0 12 .5z"/></svg>',
    "menu": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
    "up": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m18 15-6-6-6 6"/></svg>',
    "chev": '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>',
}

HEAD = """<!--sx:head-->
<meta name="description" content="{desc}">
<meta name="author" content="Subham Kumar">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta name="theme-color" content="#0a0f1c" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#f7f9fb" media="(prefers-color-scheme: light)">
<link rel="canonical" href="{url}">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&display=swap">
<link rel="stylesheet" href="assets/site.css?v={v_css}">
<script>(function(){var t;try{t=localStorage.getItem("sx-theme")}catch(e){}if(!t){t=window.matchMedia&&window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"}document.documentElement.setAttribute("data-theme",t)})();</script>
<script src="assets/site-data.js?v={v_data}" defer></script>
<script src="assets/site.js?v={v_js}" defer></script>
<!--/sx:head-->"""

HEADER = f"""<!--sx:header-->
<a class="sx-skip" href="#main">Skip to content</a>
<div class="sx-progress" aria-hidden="true"></div>
<header class="sx-header">
  <div class="sx-header__in">
    <a class="sx-brand" href="index.html" aria-label="Subham Kumar · TSF Hub home">
      <span class="sx-brand__mark">SK</span>
      <span>Subham Kumar<small>TSF Hub · time-series forecasting</small></span>
    </a>
    <nav class="sx-nav" aria-label="Main">
      <a href="index.html">Home</a>
      <a href="research.html">Research</a>
      <a href="models.html">Models</a>
      <div class="sx-drop">
        <button class="sx-drop__btn" type="button" aria-expanded="false">Learn {ICONS["chev"]}</button>
        <div class="sx-drop__menu">
          <a href="learn.html">Learning path<span>From first plot to Transformers, step by step</span></a>
          <a href="Concepts.html">Concepts<span>Stationarity, seasonality, decomposition, metrics</span></a>
          <a href="multi-view.html">Multi-view learning<span>The idea behind my research models</span></a>
          <a href="time-series-plots.html">Plots &amp; graphs<span>Every diagnostic plot, with code</span></a>
        </div>
      </div>
      <div class="sx-drop">
        <button class="sx-drop__btn" type="button" aria-expanded="false">Tools {ICONS["chev"]}</button>
        <div class="sx-drop__menu">
          <a href="forecast-simulator.html">Forecast simulator<span>Tune models on your own data</span></a>
          <a href="comparison.html">Model comparison<span>Accuracy, cost and data needs side by side</span></a>
          <a href="ai-recommender-assistant.html">AI recommender<span>Get a model shortlist for your problem</span></a>
        </div>
      </div>
    </nav>
    <div class="sx-tools">
      <button class="sx-iconbtn" type="button" data-search aria-label="Search the site">{ICONS["search"]}<span class="sx-search-label">Search</span><kbd>Ctrl K</kbd></button>
      <button class="sx-iconbtn sx-theme" type="button" aria-label="Toggle theme">{ICONS["moon"]}{ICONS["sun"]}</button>
      <a class="sx-iconbtn sx-gh" href="https://github.com/subh700" aria-label="GitHub">{ICONS["github"]}</a>
      <button class="sx-iconbtn sx-burger" type="button" aria-label="Menu" aria-expanded="false">{ICONS["menu"]}</button>
    </div>
  </div>
</header>
<!--/sx:header-->"""

FOOTER = f"""<!--sx:footer-->
<footer class="sx-footer">
  <div class="sx-footer__in">
    <div>
      <a class="sx-brand" href="index.html"><span class="sx-brand__mark">SK</span><span>Subham Kumar<small>PhD Scholar · time series</small></span></a>
      <p>Research on multi-view and quantum time-series models, and a free, open guide to {len(MODELS)} forecasting models.</p>
    </div>
    <div><h4>Learn</h4>
      <a href="models.html">Model library</a><a href="learn.html">Learning path</a><a href="Concepts.html">Concepts</a><a href="multi-view.html">Multi-view learning</a><a href="time-series-plots.html">Plots &amp; graphs</a>
    </div>
    <div><h4>Tools</h4>
      <a href="forecast-simulator.html">Forecast simulator</a><a href="comparison.html">Model comparison</a><a href="ai-recommender-assistant.html">AI recommender</a>
    </div>
    <div><h4>Research</h4>
      <a href="research.html">Papers</a>
      <a href="https://scholar.google.com/citations?user=fqi2QaQAAAAJ">Google Scholar</a>
      <a href="https://orcid.org/0009-0003-8852-6436">ORCID</a>
      <a href="https://github.com/subh700">GitHub</a>
      <a href="mailto:mlsubh700@gmail.com">mlsubh700@gmail.com</a>
    </div>
  </div>
  <div class="sx-footer__bar">
    <span>© <span data-year>{date.today().year}</span> Subham Kumar</span>
    <span>Press <span class="sx-kbd">/</span> or <span class="sx-kbd">Ctrl K</span> to search</span>
  </div>
  <button class="sx-iconbtn sx-totop" type="button" aria-label="Back to top">{ICONS["up"]}</button>
</footer>
<!--/sx:footer-->"""


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def page_info(path: Path, s: str) -> dict:
    title = clean((re.search(r"<title>(.*?)</title>", s, re.S) or [None, path.stem])[1])
    title = re.split(r"\s+[-|·]\s+(?:TSM Hub|AI Forecasting Hub|Time Series Forecasting Hub|Time Series Hub|TSF Hub).*$", title)[0]
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
    sub = ""
    if h1:
        rest = s[h1.end():]
        p = re.search(r"<p[^>]*>(.*?)</p>", rest, re.S)
        sub = clean(p.group(1)) if p else ""
    if len(sub) > 150:
        cut = sub[:150].rsplit(". ", 1)[0]
        sub = (cut if len(cut) > 60 else sub[:147].rsplit(" ", 1)[0]) + ("." if not cut.endswith(".") else "")
    return {"title": title, "sub": sub, "h1": clean(h1.group(1)) if h1 else title}


VERSIONS = {"css": "0", "js": "0", "data": "0"}


def short_hash(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()[:8]


def is_old_chrome(seg: str) -> bool:
    """The previous site's top bar: a 'TSM Hub' / 'TSF Hub' brand plus nav links."""
    return "TSM Hub" in seg or ("Hub" in seg and "nav-link" in seg)


FILES = {p.name.lower(): p.name for p in ROOT.iterdir() if p.is_file()}


def fix_link_case(s: str) -> str:
    """GitHub Pages is case-sensitive: rewrite href="concepts.html" to the real file name."""
    def sub(m):
        href, rest = m.group(1), m.group(2) or ""
        real = FILES.get(href.lower())
        return f'href="{real}{rest}"' if real and real != href else m.group(0)
    return re.sub(r'href="([A-Za-z0-9_.-]+\.html)([#?][^"]*)?"', sub, s)


def replace_block(s: str, name: str, block: str) -> tuple[str, bool]:
    pat = re.compile(rf"<!--sx:{name}-->.*?<!--/sx:{name}-->", re.S)
    if pat.search(s):
        return pat.sub(lambda _: block, s, count=1), True
    return s, False


def apply_shell(path: Path, info: dict) -> None:
    s = path.read_text(encoding="utf-8", errors="replace")
    legacy = path.name not in NEW_PAGES
    url = f"{SITE}/" if path.name == "index.html" else f"{SITE}/{path.name}"
    desc = info["sub"] or f"{info['title']}: explained with intuition, maths and Python code."
    nice_title = info["title"] if "TSF Hub" in info["title"] or path.name in NEW_PAGES else f"{info['title']} · TSF Hub"
    head = (HEAD.replace("{title}", html.escape(nice_title))
                .replace("{desc}", html.escape(desc[:200]))
                .replace("{url}", url)
                .replace("{v_css}", VERSIONS["css"]).replace("{v_js}", VERSIONS["js"]).replace("{v_data}", VERSIONS["data"]))

    # head: drop our old block and any page-level description, then re-insert
    s = re.sub(r"<!--sx:head-->.*?<!--/sx:head-->\n?", "", s, flags=re.S)
    s = re.sub(r'\s*<meta\s+name="description"[^>]*>', "", s)
    s = s.replace("</head>", head + "\n</head>", 1)
    if legacy:
        s = re.sub(r"<title>.*?</title>", f"<title>{html.escape(nice_title)}</title>", s, count=1, flags=re.S)
    # body class
    if legacy and "sx-legacy" not in s:
        s = re.sub(r"<body([^>]*?)class=\"([^\"]*)\"", r'<body\1class="\2 sx-legacy"', s, count=1)
        if "sx-legacy" not in s:
            s = re.sub(r"<body([^>]*)>", r'<body\1 class="sx-legacy">', s, count=1)
    # header
    s, ok = replace_block(s, "header", HEADER)
    if not ok:
        nav = re.search(r"<nav\b.*?</nav>", s, re.S)
        if nav:
            start, end = nav.start(), nav.end()
            # if the nav sits inside the old "TSM Hub" <header>, replace the whole header
            h0 = s.rfind("<header", 0, start)
            if h0 >= 0 and s.find("</header>", h0, start) < 0:
                h1 = s.find("</header>", end)
                if h1 >= 0 and is_old_chrome(s[h0:h1]):
                    start, end = h0, h1 + len("</header>")
            s = s[:start] + HEADER + s[end:]
        else:
            s = re.sub(r"(<body[^>]*>)", r"\1\n" + HEADER.replace("\\", "\\\\"), s, count=1)
    # legacy pages stacked a second sticky "TSM Hub" bar under the first nav:
    # drop it (the shared header replaces it); keep bars with real controls
    if legacy:
        tail = s.find("<!--/sx:header-->")
        m = re.compile(r"<header\b[^>]*sticky[^>]*>.*?</header>", re.S).search(s, tail)
        if m and is_old_chrome(m.group(0)):
            s = s[:m.start()] + s[m.end():]
    # main landmark target for the skip link
    if 'id="main"' not in s:
        s = s.replace("<!--/sx:header-->", '<!--/sx:header-->\n<span id="main"></span>', 1)
    # footer
    s, ok = replace_block(s, "footer", FOOTER)
    if not ok:
        foots = list(re.finditer(r"<footer\b.*?</footer>", s, re.S))
        if foots:
            f = foots[-1]
            s = s[:f.start()] + FOOTER + s[f.end():]
        else:
            s = s.replace("</body>", FOOTER + "\n</body>", 1)
    s = fix_link_case(s)
    path.write_text(s, encoding="utf-8")


def model_cards(models: list[dict]) -> str:
    out = []
    for m in models:
        fam = FAMILIES[m["family"]][0]
        tags = "".join(f'<span class="sx-chip sx-chip--plain">{html.escape(t)}</span>' for t in m["tags"])
        out.append(
            f'<a class="sx-card sx-model" href="{m["url"]}" data-family="{m["family"]}" '
            f'data-text="{html.escape((m["name"] + " " + m["sub"] + " " + " ".join(m["tags"])).lower())}">'
            f'<div class="sx-model__top"><span class="sx-chip{" sx-chip--violet" if m["family"] in ("transformer", "hybrid") else ""}">{fam}</span></div>'
            f'<h3>{html.escape(m["name"])}</h3><p>{html.escape(m["sub"])}</p>'
            f'<div class="sx-chips">{tags}</div><span class="sx-model__go">Read the guide →</span></a>'
        )
    return "\n".join(out)


def main() -> None:
    pages = sorted(p for p in ROOT.glob("*.html") if p.name not in SKIP)
    index, models, infos = [], [], []
    for p in pages:
        s = p.read_text(encoding="utf-8", errors="replace")
        info = page_info(p, s)
        if p.name in MODELS:
            fam, tags = MODELS[p.name]
            name = NAMES.get(p.name) or re.sub(r"\s+Model$", "", info["h1"])
            models.append({"name": name, "url": p.name, "family": fam, "tags": tags, "sub": info["sub"]})
            index.append({"t": name, "u": p.name, "c": FAMILIES[fam][0], "d": info["sub"], "k": " ".join(tags)})
        elif p.name in GUIDES:
            cat, d = GUIDES[p.name]
            index.append({"t": info["title"], "u": p.name, "c": cat, "d": d, "f": True})
        infos.append((p, info))

    index = [
        {"t": "Home", "u": "index.html", "c": "Page", "d": "Subham Kumar: research and the TSF Hub", "f": True},
        {"t": "Research & papers", "u": "research.html", "c": "Research", "d": "Publications, citations and BibTeX", "f": True},
        {"t": "MvS CNN-BiLSTM (J. Cleaner Production 2024)", "u": "research.html#mvs-cnn-bilstm", "c": "Paper",
         "d": "Multi-view stacked CNN-BiLSTM for urban PM2.5 prediction", "k": "pm2.5 air quality pollution india cnn bilstm", "f": True},
        {"t": "MvGR2 (Applied Intelligence 2026)", "u": "research.html#mvgr2", "c": "Paper",
         "d": "Multi-view gradient residual reductive model for univariate forecasting", "k": "multi-view residual univariate", "f": True},
        {"t": "Model library", "u": "models.html", "c": "Page", "d": f"All {len(models)} model guides, filterable", "f": True},
        {"t": "Learning path", "u": "learn.html", "c": "Guide", "d": "A step-by-step route through the hub", "f": True},
        {"t": "Choosing a model", "u": "learn.html#choose", "c": "Guide", "d": "Which model fits your data", "k": "select decide"},
        {"t": "Forecast accuracy metrics", "u": "learn.html#metrics", "c": "Guide", "d": "MAE, RMSE, MAPE, sMAPE, MASE", "k": "error evaluation"},
        {"t": "Multi-view learning for time series", "u": "multi-view.html", "c": "Guide", "d": "Views, fusion and stacking explained", "f": True},
        {"t": "PM2.5 dataset · 17 Indian cities", "u": "https://github.com/subh700/Pollution-Data-17-indian-cites", "c": "Dataset", "d": "Raw and preprocessed PM2.5 series", "k": "air pollution data"},
    ] + index

    (ROOT / "assets" / "site-data.js").write_text(
        "/* generated by tools/build_site.py: do not edit */\nwindow.SITE = "
        + json.dumps({"pages": index, "models": len(models)}, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8")

    VERSIONS["css"] = short_hash((ROOT / "assets" / "site.css").read_bytes())
    VERSIONS["js"] = short_hash((ROOT / "assets" / "site.js").read_bytes())
    VERSIONS["data"] = short_hash((ROOT / "assets" / "site-data.js").read_bytes())
    for p, info in infos:
        apply_shell(p, info)

    order = list(FAMILIES)
    models.sort(key=lambda m: (order.index(m["family"]), m["name"].lower()))
    counts = {f: sum(1 for m in models if m["family"] == f) for f in FAMILIES}

    lib = ROOT / "models.html"
    if lib.exists():
        s = lib.read_text(encoding="utf-8")
        s, _ = replace_block(s, "models", "<!--sx:models-->\n" + model_cards(models) + "\n<!--/sx:models-->")
        filters = '<button class="sx-filter" type="button" data-filter="all" aria-pressed="true">All <b>' + str(len(models)) + "</b></button>" + "".join(
            f'<button class="sx-filter" type="button" data-filter="{f}" aria-pressed="false">{FAMILIES[f][0]} <b>{counts[f]}</b></button>' for f in FAMILIES)
        s, _ = replace_block(s, "filters", "<!--sx:filters-->" + filters + "<!--/sx:filters-->")
        lib.write_text(s, encoding="utf-8")

    home = ROOT / "index.html"
    if home.exists():
        s = home.read_text(encoding="utf-8")
        cards = []
        for f in FAMILIES:
            have = {m["name"] for m in models if m["family"] == f}
            names = [n for n in SHOWCASE[f] if n in have]
            chips = "".join(f'<span class="sx-chip sx-chip--plain">{html.escape(n)}</span>' for n in names)
            violet = " sx-chip--violet" if f in ("transformer", "hybrid") else ""
            cards.append(
                f'<a class="sx-card" href="models.html#{f}" data-reveal><div class="sx-model__top">'
                f'<span class="sx-chip{violet}">{counts[f]} models</span></div>'
                f'<h3 class="sx-h3" style="margin-top:14px">{FAMILIES[f][0]}</h3><p>{FAMILIES[f][1]}</p>'
                f'<div class="sx-chips" style="margin-top:14px">{chips}</div></a>')
        fam_html = "\n".join(cards)
        s, _ = replace_block(s, "families", "<!--sx:families-->\n" + fam_html + "\n<!--/sx:families-->")
        s = re.sub(r'data-count="models">\d*<', f'data-count="models">{len(models)}<', s)
        home.write_text(s, encoding="utf-8")

    urls = ["index.html", "research.html", "models.html", "learn.html", "multi-view.html"] + \
        [p.name for p in pages if p.name not in NEW_PAGES]
    today = date.today().isoformat()
    sm = "\n".join(f"  <url><loc>{SITE}/{'' if u == 'index.html' else u}</loc><lastmod>{today}</lastmod></url>" for u in urls)
    (ROOT / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm}\n</urlset>\n', encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    print(f"styled {len(pages)} pages · {len(models)} models · {len(index)} search entries")


if __name__ == "__main__":
    main()
