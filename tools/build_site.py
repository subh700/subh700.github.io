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
# ---------------------------------------------------------------- new guides
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from model_pages import NEW_MODELS  # noqa: E402

FAMILIES["frontier"] = ("Foundation & quantum", "Pretrained foundation models and quantum machine learning: the research frontier.")
for _m in NEW_MODELS:
    MODELS[_m["file"]] = (_m["family"], _m["tags"])
GENERATED = {m["file"] for m in NEW_MODELS}
NEW_PAGES |= GENERATED | {"timeline.html"}

# year, reference, multivariate, exogenous inputs, prediction intervals, interpretability, data needed
# capability scale: 0 = no, 1 = partly / with extensions, 2 = yes.  data: S small, M medium, L large
META = {
    "naive.html": (None, "Classic benchmarks", 0, 0, 2, 2, "S"),
    "AR.html": (1927, "Yule (1927)", 0, 0, 2, 2, "S"),
    "MA.html": (1927, "Slutsky (1927)", 0, 0, 2, 2, "S"),
    "ARIMA.html": (1970, "Box & Jenkins (1970)", 0, 1, 2, 2, "S"),
    "SARIMAX.html": (1970, "Box & Jenkins (1970)", 0, 2, 2, 2, "S"),
    "ETS.html": (2002, "Hyndman et al. (2002)", 0, 0, 2, 2, "S"),
    "holt_winters.html": (1960, "Winters (1960)", 0, 0, 1, 2, "S"),
    "theta.html": (2000, "Assimakopoulos & Nikolopoulos (2000)", 0, 0, 2, 2, "S"),
    "tbats.html": (2011, "De Livera, Hyndman & Snyder (2011)", 0, 0, 2, 1, "M"),
    "croston.html": (1972, "Croston (1972)", 0, 0, 0, 2, "S"),
    "var.html": (1980, "Sims (1980)", 2, 1, 2, 1, "M"),
    "vecm.html": (1987, "Engle & Granger (1987)", 2, 1, 2, 2, "M"),
    "kalman_filter.html": (1960, "Kalman (1960)", 2, 2, 2, 2, "S"),
    "garch.html": (1986, "Bollerslev (1986)", 0, 1, 2, 2, "M"),
    "arima_garch.html": (1986, "Bollerslev (1986) + Box-Jenkins", 0, 1, 2, 2, "M"),
    "Prophet.html": (2018, "Taylor & Letham (2018)", 0, 2, 2, 2, "S"),
    "svr.html": (1996, "Drucker et al. (1996)", 2, 2, 0, 0, "M"),
    "random_forest.html": (2001, "Breiman (2001)", 2, 2, 1, 1, "M"),
    "gradient_boosting_regressor.html": (2001, "Friedman (2001)", 2, 2, 1, 1, "M"),
    "xgboost.html": (2016, "Chen & Guestrin (2016)", 2, 2, 1, 1, "M"),
    "lightgbm.html": (2017, "Ke et al. (2017)", 2, 2, 1, 1, "M"),
    "catboost.html": (2018, "Prokhorenkova et al. (2018)", 2, 2, 1, 1, "M"),
    "elastic_net.html": (2005, "Zou & Hastie (2005)", 2, 2, 0, 2, "S"),
    "stacking_ensemble.html": (1992, "Wolpert (1992)", 2, 2, 0, 0, "M"),
    "gaussian_process.html": (2006, "Rasmussen & Williams (2006)", 1, 2, 2, 1, "S"),
    "conformal.html": (2005, "Vovk, Gammerman & Shafer (2005)", 2, 2, 2, 1, "M"),
    "LSTM.html": (1997, "Hochreiter & Schmidhuber (1997)", 2, 2, 0, 0, "L"),
    "gru.html": (2014, "Cho et al. (2014)", 2, 2, 0, 0, "L"),
    "biLSTM.html": (2005, "Graves & Schmidhuber (2005)", 2, 2, 0, 0, "L"),
    "biGRU.html": (None, "Bidirectional GRU", 2, 2, 0, 0, "L"),
    "cnn_lstm.html": (None, "CNN feature extractor + LSTM", 2, 2, 0, 0, "L"),
    "tcn.html": (2018, "Bai, Kolter & Koltun (2018)", 2, 2, 0, 0, "L"),
    "wavenet.html": (2016, "van den Oord et al. (2016)", 2, 2, 1, 0, "L"),
    "deepar.html": (2020, "Salinas et al. (2020)", 2, 2, 2, 0, "L"),
    "dssm.html": (2018, "Rangapuram et al. (2018)", 2, 2, 2, 1, "L"),
    "n_beats.html": (2020, "Oreshkin et al. (2020)", 0, 0, 0, 1, "M"),
    "nhits.html": (2023, "Challu et al. (2023)", 0, 1, 1, 1, "M"),
    "tide.html": (2023, "Das et al. (2023)", 1, 2, 1, 0, "L"),
    "dlinear.html": (2023, "Zeng et al. (2023)", 1, 0, 0, 2, "M"),
    "timesnet.html": (2023, "Wu et al. (2023)", 2, 1, 0, 0, "L"),
    "transformer.html": (2017, "Vaswani et al. (2017)", 2, 2, 0, 0, "L"),
    "informer.html": (2021, "Zhou et al. (2021)", 2, 1, 0, 0, "L"),
    "autoformer.html": (2021, "Wu et al. (2021)", 2, 1, 0, 1, "L"),
    "fedformer.html": (2022, "Zhou et al. (2022)", 2, 1, 0, 1, "L"),
    "tft.html": (2021, "Lim et al. (2021)", 2, 2, 2, 2, "L"),
    "patchtst.html": (2023, "Nie et al. (2023)", 2, 0, 0, 0, "L"),
    "itransformer.html": (2024, "Liu et al. (2024)", 2, 1, 0, 0, "L"),
    "arima_lstm.html": (2003, "Zhang (2003): ARIMA + neural net hybrid", 0, 1, 0, 1, "M"),
    "arima_transformer.html": (None, "ARIMA + Transformer residuals", 0, 1, 0, 1, "L"),
    "prophet_lstm.html": (None, "Prophet + LSTM residuals", 0, 2, 0, 1, "M"),
    "prophet_xgboost.html": (None, "Prophet + XGBoost residuals", 0, 2, 0, 1, "M"),
    "wavenet_rnn_hybrid.html": (None, "WaveNet + RNN", 2, 2, 0, 0, "L"),
    "neural_prophet.html": (2021, "Triebe et al. (2021)", 0, 2, 2, 2, "M"),
    "foundation_models.html": (2024, "Chronos, TimesFM, Moirai (2024)", 1, 1, 2, 0, "S"),
    "quantum_ml.html": (2022, "Chen, Yoo & Fang (2022): QLSTM", 1, 1, 0, 0, "S"),
}
CAP_LABELS = [("mv", "Multivariate"), ("exo", "External inputs"), ("pi", "Prediction intervals"), ("interp", "Interpretable")]
DATA_LABEL = {"S": "Small (hundreds of points)", "M": "Medium (thousands)", "L": "Large (tens of thousands+)"}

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
    **{m["file"]: m["name"] for m in NEW_MODELS},
}
SHOWCASE = {  # representative models shown on the homepage family cards
    "classical": ["ARIMA", "Theta", "TBATS", "GARCH"],
    "ml": ["XGBoost", "LightGBM", "CatBoost", "Conformal prediction"],
    "deep": ["LSTM", "N-HiTS", "DLinear", "TimesNet"],
    "transformer": ["PatchTST", "iTransformer", "Temporal Fusion Transformer", "Informer"],
    "hybrid": ["ARIMA-LSTM", "Prophet-XGBoost", "NeuralProphet", "WaveNet-RNN"],
    "frontier": ["Foundation models", "Quantum ML"],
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
          <a href="timeline.html">Timeline<span>A century of forecasting models</span></a>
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
      <a href="models.html">Model library</a><a href="learn.html">Learning path</a><a href="Concepts.html">Concepts</a><a href="multi-view.html">Multi-view learning</a><a href="time-series-plots.html">Plots &amp; graphs</a><a href="timeline.html">Timeline</a>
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
RELATED: dict[str, str] = {}


def short_hash(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()[:8]


def is_old_chrome(seg: str) -> bool:
    """The previous site's top bar: a 'TSM Hub' / 'TSF Hub' brand plus nav links."""
    return "TSM Hub" in seg or ("Hub" in seg and "nav-link" in seg)


FILES: dict[str, str] = {}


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
    if path.name in RELATED:
        s, ok = replace_block(s, "related", RELATED[path.name])
        if not ok:
            s = s.replace("<!--sx:footer-->", RELATED[path.name] + "\n<!--sx:footer-->", 1)
    s = fix_link_case(s)
    path.write_text(s, encoding="utf-8")


def highlight(code: str) -> str:
    """Tiny Python highlighter on top of tokenize: keywords, strings, comments, numbers, def names."""
    import io
    import keyword
    import tokenize
    starts = [0]
    for line in code.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    off = lambda rc: starts[rc[0] - 1] + rc[1] if rc[0] - 1 < len(starts) else len(code)
    out, pos, prev = [], 0, ""
    fs_lo, fs_hi = getattr(tokenize, "FSTRING_START", -1), getattr(tokenize, "FSTRING_END", -2)
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(code).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return html.escape(code)
    for tok in toks:
        a, b = off(tok.start), off(tok.end)
        if b <= a or a < pos:
            continue
        cls = None
        if tok.type == tokenize.COMMENT:
            cls = "c"
        elif tok.type == tokenize.STRING or fs_lo <= tok.type <= fs_hi:
            cls = "s"
        elif tok.type == tokenize.NUMBER:
            cls = "n"
        elif tok.type == tokenize.NAME and keyword.iskeyword(tok.string):
            cls = "k"
        elif tok.type == tokenize.NAME and prev in ("def", "class"):
            cls = "n"
        if tok.type == tokenize.NAME:
            prev = tok.string
        if not cls:
            continue
        out.append(html.escape(code[pos:a]))
        out.append(f'<span class="{cls}">{html.escape(code[a:b])}</span>')
        pos = b
    out.append(html.escape(code[pos:]))
    return "".join(out)


def cap_badge(v: int) -> str:
    return ['<span class="cap cap--no">✗ No</span>', '<span class="cap cap--part">◐ Partly</span>', '<span class="cap cap--yes">✓ Yes</span>'][v]


def render_model_page(m: dict) -> str:
    year, ref, mv, exo, pi, interp, data = META[m["file"]]
    fam = FAMILIES[m["family"]][0]
    code = (ROOT / "examples" / m["example"]).read_text(encoding="utf-8")
    tested = ('<span class="sx-chip">✓ Tested: runs end to end</span>' if m["tested"] else
              '<span class="sx-chip sx-chip--amber">Follows the library’s documented API · needs PyTorch/TensorFlow, not run here</span>')
    li = lambda xs: "".join(f"<li>{x}</li>" for x in xs)
    params = "".join(f"<tr><td><code>{html.escape(a)}</code></td><td>{html.escape(b)}</td><td>{html.escape(c)}</td></tr>" for a, b, c in m["params"])
    refs = "".join(f"<li>{r}</li>" for r in m["refs"])
    chips = "".join(f'<span class="sx-chip sx-chip--plain">{html.escape(t)}</span>' for t in m["tags"])
    violet = " sx-chip--violet" if m["family"] in ("transformer", "hybrid", "frontier") else ""
    toc = [("overview", "Overview"), ("how", "How it works"), ("when", "When to use it"), ("params", "Key settings"),
           ("code", "Python example"), ("tips", "Tips &amp; pitfalls"), ("refs", "References")]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(m["name"])} · TSF Hub</title>
<script>window.MathJax = {{ tex: {{ inlineMath: [["\\\\(", "\\\\)"]] }}, svg: {{ fontCache: "global" }} }};</script>
<script src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-svg.js" defer></script>
</head>
<body>
<!--sx:header--><!--/sx:header-->
<!-- generated by tools/build_site.py from tools/model_pages.py: edit the content there -->
<main class="sx-wrap mp">
  <nav class="mp-crumbs" aria-label="Breadcrumb"><a href="models.html">Model library</a><span>/</span><a href="models.html#{m["family"]}">{fam}</a><span>/</span>{html.escape(m["name"])}</nav>
  <header class="mp-hero">
    <div class="sx-chips"><span class="sx-chip{violet}">{fam}</span>{f'<span class="sx-chip sx-chip--amber">{year}</span>' if year else ''}{chips}</div>
    <h1 class="sx-h1">{html.escape(m["name"])}</h1>
    <p class="mp-full">{html.escape(m["full"])}</p>
    <p class="sx-lead">{m["lead"]}</p>
  </header>
  <div class="mp-grid">
    <article class="prose mp-body">
      <h2 id="overview">Overview</h2>
      {m["overview"]}
      <h2 id="how">How it works</h2>
      {m["how"]}
      <h2 id="when">When to use it</h2>
      <div class="mp-two">
        <div class="mp-yes"><h3>Use it for</h3><ul>{li(m["use"])}</ul></div>
        <div class="mp-no"><h3>Avoid it for</h3><ul>{li(m["avoid"])}</ul></div>
      </div>
      <h2 id="params">Key settings</h2>
      <div style="overflow-x:auto"><table class="sx-table"><thead><tr><th>Setting</th><th>What it controls</th><th>Typical value</th></tr></thead><tbody>{params}</tbody></table></div>
      <h2 id="code">Python example</h2>
      <div class="mp-codebar">{tested}<a class="sx-link" href="examples/{m["example"]}" download>Download {m["example"]}</a></div>
      <div style="position:relative"><pre class="sx-code" id="code-block">{highlight(code)}</pre><button class="sx-copy" type="button" data-copy="#code-block">Copy code</button></div>
      <h2 id="tips">Tips &amp; pitfalls</h2>
      <ul>{li(m["tips"])}</ul>
      <h2 id="refs">References</h2>
      <ol class="mp-refs">{refs}</ol>
    </article>
    <aside class="mp-side">
      <div class="sx-card mp-glance">
        <h3 class="sx-h3">At a glance</h3>
        <dl>
          <dt>Best for</dt><dd>{html.escape(m["best"])}</dd>
          <dt>Introduced</dt><dd>{(str(year) + " · ") if year else ""}{html.escape(ref)}</dd>
          <dt>Data needed</dt><dd>{DATA_LABEL[data]}</dd>
          <dt>Multivariate</dt><dd>{cap_badge(mv)}</dd>
          <dt>External inputs</dt><dd>{cap_badge(exo)}</dd>
          <dt>Prediction intervals</dt><dd>{cap_badge(pi)}</dd>
          <dt>Interpretable</dt><dd>{cap_badge(interp)}</dd>
          <dt>Libraries</dt><dd>{html.escape(m["lib"])}</dd>
        </dl>
      </div>
      <nav class="sx-card mp-toc" aria-label="On this page"><h3 class="sx-h3">On this page</h3>{"".join(f'<a href="#{a}">{b}</a>' for a, b in toc)}</nav>
      <a class="sx-btn sx-btn--ghost" href="models.html?compare={m["file"]}" style="width:100%;justify-content:center">Compare with other models</a>
    </aside>
  </div>
</main>
<!--sx:related--><!--/sx:related-->
<!--sx:footer--><!--/sx:footer-->
</body>
</html>
"""


def shorten(text: str, n: int) -> str:
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0].rstrip(",;:.") + "…"


def related_block(page: str, models: list[dict]) -> str:
    me = next(m for m in models if m["url"] == page)
    same = [m for m in models if m["family"] == me["family"]]
    i = same.index(me)
    prev_m, next_m = same[i - 1] if i > 0 else None, same[i + 1] if i + 1 < len(same) else None
    others = [m for m in same if m is not me]
    # nearest neighbours in the family list, then wrap around
    others.sort(key=lambda m: min(abs(same.index(m) - i), len(same) - abs(same.index(m) - i)))
    cards = "".join(
        f'<a class="sx-card sx-related__card" href="{m["url"]}"><b>{html.escape(m["name"])}</b><span>{html.escape(shorten(m["sub"], 96))}</span></a>'
        for m in others[:4])
    fam = FAMILIES[me["family"]][0]
    pn = (f'<a class="sx-related__pn" href="{prev_m["url"]}"><small>← Previous</small>{html.escape(prev_m["name"])}</a>' if prev_m else "<span></span>") + \
         (f'<a class="sx-related__pn" href="{next_m["url"]}" style="text-align:right"><small>Next →</small>{html.escape(next_m["name"])}</a>' if next_m else "<span></span>")
    return f"""<!--sx:related-->
<section class="sx-related" aria-label="Related models">
  <div class="sx-wrap">
    <div class="sx-related__head"><div><span class="sx-eyebrow">{fam}</span><h2 class="sx-h2" style="font-size:26px">Related models</h2></div>
      <a class="sx-btn sx-btn--ghost" href="models.html?compare={page}">Compare side by side →</a></div>
    <div class="sx-grid sx-grid--4">{cards}</div>
    <div class="sx-related__nav">{pn}</div>
  </div>
</section>
<!--/sx:related-->"""


def model_cards(models: list[dict]) -> str:
    out = []
    for m in models:
        fam = FAMILIES[m["family"]][0]
        year, ref, mv, exo, pi, interp, data = META[m["url"]]
        tags = "".join(f'<span class="sx-chip sx-chip--plain">{html.escape(t)}</span>' for t in m["tags"])
        violet = " sx-chip--violet" if m["family"] in ("transformer", "hybrid", "frontier") else ""
        new = '<span class="sx-chip sx-chip--amber">New</span>' if m["url"] in GENERATED else ""
        text = (m["name"] + " " + m["sub"] + " " + " ".join(m["tags"]) + " " + fam + " " + ref).lower()
        out.append(
            f'<article class="sx-card sx-model is-hover" data-family="{m["family"]}" data-text="{html.escape(text)}" '
            f'data-name="{html.escape(m["name"])}" data-url="{m["url"]}" data-year="{year or ""}" data-ref="{html.escape(ref)}" '
            f'data-mv="{mv}" data-exo="{exo}" data-pi="{pi}" data-interp="{interp}" data-data="{data}" data-fam="{html.escape(fam)}">'
            f'<div class="sx-model__top"><span class="sx-chip{violet}">{fam}</span>{new}'
            f'<button class="sx-cmp" type="button" aria-pressed="false" aria-label="Add {html.escape(m["name"])} to comparison">+ Compare</button></div>'
            f'<h3><a class="sx-model__link" href="{m["url"]}">{html.escape(m["name"])}</a></h3>'
            f'<p>{html.escape(m["sub"])}</p><div class="sx-chips">{tags}</div>'
            f'<div class="sx-model__meta"><span>{year or "—"}</span><span>{html.escape(DATA_LABEL[data].split(" (")[0])} data</span></div></article>'
        )
    return "\n".join(out)


def timeline_html(models: list[dict]) -> str:
    dated = sorted((m for m in models if META[m["url"]][0]), key=lambda m: (META[m["url"]][0], m["name"]))
    by_decade: dict[int, list] = {}
    for m in dated:
        by_decade.setdefault(META[m["url"]][0] // 10 * 10, []).append(m)
    blocks = []
    for dec, ms in by_decade.items():
        items = "".join(
            f'<a class="tl-item" href="{m["url"]}" data-family="{m["family"]}"><span class="tl-year">{META[m["url"]][0]}</span>'
            f'<span class="tl-body"><b>{html.escape(m["name"])}</b><small>{html.escape(META[m["url"]][1])} · {FAMILIES[m["family"]][0]}</small></span></a>'
            for m in ms)
        blocks.append(f'<section class="tl-decade" data-reveal><h2 class="tl-dec">{dec}s</h2><div class="tl-items">{items}</div></section>')
    counts = {}
    for m in dated:
        counts[META[m["url"]][0] // 10 * 10] = counts.get(META[m["url"]][0] // 10 * 10, 0) + 1
    top = max(counts.values())
    bars = "".join(f'<div title="{d}s: {c} models"><i style="height:{c / top * 100:.0f}%"></i><span>{d}s</span></div>'
                   for d, c in sorted(counts.items()))
    return (f'<div class="tl-hist" role="img" aria-label="Number of models introduced per decade">{bars}</div>'
            f'<p class="sx-muted" style="font-size:14px;margin:8px 0 0">{len(dated)} dated models; hybrids and practitioner recipes without a single origin are left out.</p>'
            + "".join(blocks))


def main() -> None:
    # 1. generate the new model guides from tools/model_pages.py (shell added below)
    for m in NEW_MODELS:
        (ROOT / m["file"]).write_text(render_model_page(m), encoding="utf-8")
    FILES.update({p.name.lower(): p.name for p in ROOT.iterdir() if p.is_file()})

    # 2. collect page info, the model catalogue and the search index
    pages = sorted(p for p in ROOT.glob("*.html") if p.name not in SKIP)
    index, models, infos = [], [], []
    for p in pages:
        s = p.read_text(encoding="utf-8", errors="replace")
        info = page_info(p, s)
        gen = next((m for m in NEW_MODELS if m["file"] == p.name), None)
        if gen:
            info["sub"] = re.sub(r"<[^>]+>", "", gen["lead"])
            info["title"] = gen["name"]
        if p.name in MODELS:
            fam, tags = MODELS[p.name]
            name = NAMES.get(p.name) or re.sub(r"\s+Model$", "", info["h1"])
            models.append({"name": name, "url": p.name, "family": fam, "tags": tags, "sub": info["sub"]})
            index.append({"t": name, "u": p.name, "c": FAMILIES[fam][0], "d": info["sub"], "k": " ".join(tags) + " " + META[p.name][1]})
        elif p.name in GUIDES:
            cat, d = GUIDES[p.name]
            index.append({"t": info["title"], "u": p.name, "c": cat, "d": d, "f": True})
        infos.append((p, info))

    order = list(FAMILIES)
    models.sort(key=lambda m: (order.index(m["family"]), m["name"].lower()))
    counts = {f: sum(1 for m in models if m["family"] == f) for f in FAMILIES}
    missing = [m["url"] for m in models if m["url"] not in META]
    if missing:
        raise SystemExit(f"META missing for: {missing}")
    for m in models:
        RELATED[m["url"]] = related_block(m["url"], models)

    index = [
        {"t": "Home", "u": "index.html", "c": "Page", "d": "Subham Kumar: research and the TSF Hub", "f": True},
        {"t": "Research & papers", "u": "research.html", "c": "Research", "d": "Publications, citations and BibTeX", "f": True},
        {"t": "MvS CNN-BiLSTM (J. Cleaner Production 2024)", "u": "research.html#mvs-cnn-bilstm", "c": "Paper",
         "d": "Multi-view stacked CNN-BiLSTM for urban PM2.5 prediction", "k": "pm2.5 air quality pollution india cnn bilstm", "f": True},
        {"t": "MvGR2 (Applied Intelligence 2026)", "u": "research.html#mvgr2", "c": "Paper",
         "d": "Multi-view gradient residual reductive model for univariate forecasting", "k": "multi-view residual univariate", "f": True},
        {"t": "Model library", "u": "models.html", "c": "Page", "d": f"All {len(models)} model guides: filter, sort, compare", "f": True, "k": "compare"},
        {"t": "Timeline of forecasting models", "u": "timeline.html", "c": "Guide", "d": "From Yule (1927) to foundation models", "k": "history year", "f": True},
        {"t": "Learning path", "u": "learn.html", "c": "Guide", "d": "A step-by-step route through the hub", "f": True},
        {"t": "Choosing a model", "u": "learn.html#choose", "c": "Guide", "d": "Which model fits your data", "k": "select decide"},
        {"t": "Forecast accuracy metrics", "u": "learn.html#metrics", "c": "Guide", "d": "MAE, RMSE, MAPE, sMAPE, MASE", "k": "error evaluation"},
        {"t": "Multi-view learning for time series", "u": "multi-view.html", "c": "Guide", "d": "Views, fusion and stacking explained", "f": True},
        {"t": "PM2.5 dataset · 17 Indian cities", "u": "https://github.com/subh700/Pollution-Data-17-indian-cites", "c": "Dataset", "d": "Raw and preprocessed PM2.5 series", "k": "air pollution data"},
    ] + index

    # 3. page bodies that list models
    lib = ROOT / "models.html"
    if lib.exists():
        s = lib.read_text(encoding="utf-8")
        s, _ = replace_block(s, "models", "<!--sx:models-->\n" + model_cards(models) + "\n<!--/sx:models-->")
        filters = '<button class="sx-filter" type="button" data-filter="all" aria-pressed="true">All <b>' + str(len(models)) + "</b></button>" + "".join(
            f'<button class="sx-filter" type="button" data-filter="{f}" aria-pressed="false">{FAMILIES[f][0]} <b>{counts[f]}</b></button>' for f in FAMILIES)
        s, _ = replace_block(s, "filters", "<!--sx:filters-->" + filters + "<!--/sx:filters-->")
        s = re.sub(r'data-count="models">\d*<', f'data-count="models">{len(models)}<', s)
        lib.write_text(s, encoding="utf-8")

    home = ROOT / "index.html"
    if home.exists():
        s = home.read_text(encoding="utf-8")
        cards = []
        for f in FAMILIES:
            have = {m["name"] for m in models if m["family"] == f}
            names = [n for n in SHOWCASE[f] if n in have]
            chips = "".join(f'<span class="sx-chip sx-chip--plain">{html.escape(n)}</span>' for n in names)
            violet = " sx-chip--violet" if f in ("transformer", "hybrid", "frontier") else ""
            cards.append(
                f'<a class="sx-card" href="models.html#{f}" data-reveal><div class="sx-model__top">'
                f'<span class="sx-chip{violet}">{counts[f]} model{"s" if counts[f] != 1 else ""}</span></div>'
                f'<h3 class="sx-h3" style="margin-top:14px">{FAMILIES[f][0]}</h3><p>{FAMILIES[f][1]}</p>'
                f'<div class="sx-chips" style="margin-top:14px">{chips}</div></a>')
        s, _ = replace_block(s, "families", "<!--sx:families-->\n" + "\n".join(cards) + "\n<!--/sx:families-->")
        s = re.sub(r'data-count="models">\d*<', f'data-count="models">{len(models)}<', s)
        s = re.sub(r"TSF Hub: \d+ model guides", f"TSF Hub: {len(models)} model guides", s)
        home.write_text(s, encoding="utf-8")

    tl = ROOT / "timeline.html"
    if tl.exists():
        s = tl.read_text(encoding="utf-8")
        s, _ = replace_block(s, "timeline", "<!--sx:timeline-->\n" + timeline_html(models) + "\n<!--/sx:timeline-->")
        tl.write_text(s, encoding="utf-8")

    # 4. search index + cache-busting versions, then the shared shell on every page
    (ROOT / "assets" / "site-data.js").write_text(
        "/* generated by tools/build_site.py: do not edit */\nwindow.SITE = "
        + json.dumps({"pages": index, "models": len(models)}, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8")
    VERSIONS["css"] = short_hash((ROOT / "assets" / "site.css").read_bytes())
    VERSIONS["js"] = short_hash((ROOT / "assets" / "site.js").read_bytes())
    VERSIONS["data"] = short_hash((ROOT / "assets" / "site-data.js").read_bytes())
    for p, info in infos:
        apply_shell(p, info)

    # 5. sitemap
    urls = ["index.html"] + [p.name for p in pages if p.name not in ("index.html", "404.html")]
    today = date.today().isoformat()
    sm = "\n".join(f"  <url><loc>{SITE}/{'' if u == 'index.html' else u}</loc><lastmod>{today}</lastmod></url>" for u in urls)
    (ROOT / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm}\n</urlset>\n', encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    print(f"styled {len(pages)} pages · {len(models)} models ({len(NEW_MODELS)} generated) · {len(index)} search entries")


if __name__ == "__main__":
    main()
