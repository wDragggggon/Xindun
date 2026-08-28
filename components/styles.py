from __future__ import annotations

import streamlit as st


GLOBAL_CSS = r"""
<style>
:root {
  --navy: #0B1F3A;
  --navy-2: #102A43;
  --blue: #176BCE;
  --cyan: #16A7B7;
  --bg: #F4F7FB;
  --card: #FFFFFF;
  --text: #102A43;
  --body: #334E68;
  --muted: #7B8DA3;
  --border: #DCE5EF;
  --high: #D64545;
  --medium: #D9912B;
  --low: #23865B;
}

html, body, [class*="css"], [data-testid="stAppViewContainer"] {
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", "PingFang SC", sans-serif;
  font-size: 15px;
  line-height: 1.5;
  color: var(--text);
  -webkit-font-smoothing: antialiased;
}
[data-testid="stAppViewContainer"] { background: var(--bg); }
[data-testid="stHeader"] { height:2.75rem; background: rgba(244,247,251,.88); backdrop-filter: blur(10px); }
[data-testid="stSidebarCollapsedControl"] {
  display: flex !important;
  visibility: visible !important;
  position: fixed !important;
  top: .45rem;
  left: .55rem;
  z-index: 1000000;
}
[data-testid="stSidebarCollapsedControl"] button {
  color: #176BCE !important;
  background: #FFFFFF !important;
  border: 1px solid #DCE5EF !important;
  border-radius: 9px !important;
  box-shadow: 0 4px 14px rgba(16,42,67,.14) !important;
}
#MainMenu, footer { visibility: hidden; }
.block-container { padding: 2.15rem 1.5rem 1.5rem; max-width: 1520px; }
.block-container > [data-testid="stVerticalBlock"] { gap:.82rem; }
[data-testid="stHorizontalBlock"] { gap:.75rem; }
[data-testid="stWidgetLabel"] p { font-size:12.5px; color:#526A80; }
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p { font-size:13.5px; line-height:1.6; }

[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #091B33 0%, #102A43 100%);
  border-right: 1px solid rgba(255,255,255,.06);
}
[data-testid="stSidebarHeader"] { height:2.1rem; min-height:2.1rem; padding:.2rem 0; }
[data-testid="stSidebarUserContent"] { padding:1.1rem .8rem .9rem; }
[data-testid="stSidebar"] * { color: #EAF1F8; }
[data-testid="stSidebar"] .stRadio > label { display: none; }
[data-testid="stSidebar"] .stRadio [role="radiogroup"] { gap: .35rem; }
[data-testid="stSidebar"] .stRadio label {
  background: transparent;
  border: 1px solid transparent;
  border-radius: 10px;
  padding: .68rem .72rem;
  transition: .18s ease;
}
[data-testid="stSidebar"] .stRadio label:hover { background: rgba(255,255,255,.07); }
[data-testid="stSidebar"] .stRadio label:has(input:checked) {
  background: linear-gradient(90deg, rgba(30,111,220,.45), rgba(22,167,183,.16));
  border-color: rgba(100,181,246,.28);
  box-shadow: inset 3px 0 0 #4BA3FF;
}
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div > div:first-child { display:none; }
[data-testid="stSidebar"] .stButton > button {
  width:100%; justify-content:flex-start; background:transparent; color:#DCE9F5;
  border:1px solid transparent; padding:.66rem .78rem; min-height:2.65rem; font-size:15px; font-weight:650; box-shadow:none;
}
[data-testid="stSidebar"] .stButton > button:hover {
  background:rgba(255,255,255,.07); color:#FFF; border-color:rgba(255,255,255,.08);
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] {
  color:#FFF; background:linear-gradient(90deg,rgba(30,111,220,.48),rgba(22,167,183,.18));
  border-color:rgba(100,181,246,.28); box-shadow:inset 3px 0 0 #4BA3FF;
}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { margin-bottom: 0; }

.brand-wrap { padding: .15rem .2rem .9rem; }
.brand-mark {
  width: 40px; height: 40px; border-radius: 12px;
  display: inline-flex; align-items: center; justify-content: center;
  color: white; font-size: 22px; font-weight: 800;
  background: linear-gradient(135deg, #2477E5, #14B8A6);
  box-shadow: 0 6px 18px rgba(22,119,255,.24);
  margin-bottom: .55rem;
}
.brand-name { font-size: 23px; font-weight: 750; letter-spacing: .06em; color: white; }
.brand-en { font-size: 10.5px; line-height: 1.5; color: #A9BDD1; margin-top: .25rem; letter-spacing: .045em; }
.side-section { font-size: 11px; color: #8FA9C2; letter-spacing: .13em; margin: .45rem .68rem .14rem; }
.side-status {
  margin-top: .9rem; padding: .75rem .8rem; border-radius: 10px;
  background: rgba(255,255,255,.055); border: 1px solid rgba(255,255,255,.08);
}
.side-status-row { display:flex; justify-content:space-between; gap:8px; font-size:11.5px; padding:.22rem 0; color:#B9CAD9; }
.side-status-row strong { color:#EAF4FF; font-weight:600; }
.status-dot { display:inline-block; width:7px; height:7px; border-radius:50%; background:#4ADE80; box-shadow:0 0 0 4px rgba(74,222,128,.12); margin-right:7px; }

.page-header {
  display:flex; justify-content:space-between; align-items:flex-start; gap:24px;
  margin: 0 0 .82rem;
}
.page-title { font-size: 27px; font-weight: 740; letter-spacing: -.025em; color:var(--text); line-height:1.15; }
.page-subtitle { font-size: 13px; color:var(--muted); margin-top:.3rem; }
.header-meta { display:flex; align-items:center; justify-content:flex-end; gap:6px; flex-wrap:wrap; padding-top:.05rem; }
.meta-pill { padding:.32rem .54rem; border-radius:999px; font-size:10.5px; color:#49647C; background:#FFF; border:1px solid var(--border); }
.demo-pill { color:#8B5B00; background:#FFF7E6; border-color:#F3D7A0; font-weight:700; letter-spacing:.04em; }

.xd-card {
  background:var(--card); border:1px solid var(--border); border-radius:11px;
  box-shadow:0 4px 14px rgba(16,42,67,.04); padding:.78rem .85rem;
}
.xd-card-title { font-size:13px; font-weight:700; color:var(--text); }
.xd-card-sub { font-size:12px; color:var(--muted); margin-top:.18rem; }
.section-head { display:flex; justify-content:space-between; align-items:center; margin:.1rem 0 .45rem; }
.section-title { font-size:17px; font-weight:720; color:var(--text); }
.section-note { font-size:11px; color:var(--muted); }

.kpi-card {
  min-height:112px; background:#FFF; border:1px solid var(--border); border-radius:11px;
  padding:.78rem .88rem; box-shadow:0 4px 14px rgba(16,42,67,.04); position:relative; overflow:hidden;
}
.kpi-card:after { content:""; position:absolute; right:-26px; bottom:-40px; width:86px; height:86px; border-radius:50%; background:var(--kpi-soft,#EDF5FF); }
.kpi-top { display:flex; align-items:center; justify-content:space-between; }
.kpi-label { color:#61788E; font-size:12.5px; font-weight:650; }
.kpi-icon { width:26px; height:26px; border-radius:8px; display:flex; align-items:center; justify-content:center; background:var(--kpi-soft,#EDF5FF); color:var(--kpi-color,#176BCE); font-size:12px; font-weight:800; }
.kpi-value { font-size:29px; line-height:1; font-weight:760; color:var(--text); margin-top:.52rem; }
.kpi-delta { margin-top:.35rem; font-size:11px; color:#6D8295; }
.delta-up { color:var(--high); font-weight:700; }
.delta-down { color:var(--low); font-weight:700; }

.risk-badge { display:inline-flex; align-items:center; gap:6px; border-radius:999px; padding:.27rem .55rem; font-size:11px; font-weight:800; letter-spacing:.045em; }
.risk-HIGH { color:#B93131; background:#FCEAEA; border:1px solid #F5C8C8; }
.risk-MEDIUM { color:#9B6511; background:#FFF4DE; border:1px solid #F4D5A2; }
.risk-LOW { color:#1F7650; background:#E9F7F0; border:1px solid #C5E7D6; }
.status-badge { display:inline-block; padding:.27rem .52rem; border-radius:7px; font-size:11px; color:#51687D; background:#F1F5F9; border:1px solid #DFE8F0; }

.patient-row {
  display:grid; grid-template-columns:1.05fr .72fr .7fr 2.1fr .82fr .78fr; gap:10px;
  align-items:center; padding:.56rem .65rem; background:#FFF; border-bottom:1px solid #EDF2F7;
  font-size:12.5px;
}
.patient-row:hover { background:#F8FBFF; }
.patient-row.header { color:#71869A; font-size:11px; font-weight:700; background:#F8FAFD; border-radius:9px 9px 0 0; }
.patient-id { font-weight:750; color:#175FAE; }
.factor-text { color:#4D657A; overflow:hidden; white-space:nowrap; text-overflow:ellipsis; }
.score-strong { font-size:14px; font-weight:760; color:var(--text); }

.rank-row { display:grid; grid-template-columns:25px 1fr auto; gap:8px; align-items:center; padding:.5rem 0; border-bottom:1px solid #EDF2F7; }
.rank-num { width:22px; height:22px; border-radius:7px; display:flex; align-items:center; justify-content:center; font-size:10px; font-weight:750; color:#176BCE; background:#EDF5FF; }
.rank-title { font-size:12.5px; font-weight:700; color:var(--text); }
.rank-sub { font-size:11px; color:var(--muted); margin-top:.16rem; }
.rank-delta { font-size:13px; font-weight:760; color:var(--high); }

.profile-strip { display:grid; grid-template-columns:repeat(6,1fr); gap:1px; background:var(--border); border:1px solid var(--border); border-radius:11px; overflow:hidden; margin-bottom:.65rem; }
.profile-item { background:#FFF; padding:.58rem .7rem; min-height:58px; }
.profile-label { font-size:11px; color:var(--muted); margin-bottom:.3rem; }
.profile-value { font-size:13px; color:var(--text); font-weight:650; }
.risk-hero { min-height:150px; padding:.9rem 1rem; border-radius:12px; color:#FFF; position:relative; overflow:hidden; background:linear-gradient(135deg,#153A66 0%,#0F2744 100%); }
.risk-hero:after { content:""; position:absolute; width:180px; height:180px; border-radius:50%; right:-65px; top:-55px; background:rgba(255,255,255,.06); }
.risk-eyebrow { font-size:11px; opacity:.76; letter-spacing:.12em; }
.risk-level { font-size:22px; font-weight:800; margin-top:.4rem; }
.risk-score { font-size:40px; line-height:1; font-weight:800; margin-top:.3rem; }
.risk-meta { font-size:11px; color:#C9D9EA; margin-top:.52rem; }
.factor-chip { display:inline-block; padding:.31rem .48rem; margin:.13rem .16rem .13rem 0; border-radius:7px; font-size:11px; color:#31556F; background:#EFF6FB; border:1px solid #D8E8F4; }

.timeline-item { display:grid; grid-template-columns:92px 18px minmax(0,1fr); column-gap:12px; position:relative; padding:0 0 .72rem; }
.timeline-time { font-size:12px; font-weight:750; color:#49647C; line-height:1.35; padding:.05rem .15rem 0 0; text-align:right; white-space:nowrap; }
.timeline-rail { position:relative; min-height:100%; }
.timeline-rail:before { content:""; position:absolute; width:2px; top:13px; bottom:-12px; left:50%; transform:translateX(-50%); background:#DCE7F0; }
.timeline-dot { width:13px; height:13px; margin:0 auto; border-radius:50%; background:#FFF; border:3px solid var(--event-color,#176BCE); position:relative; z-index:2; }
.timeline-card { background:#FFF; border:1px solid var(--border); border-radius:9px; padding:.55rem .65rem; }
.timeline-title { font-size:12.5px; font-weight:720; color:var(--text); }
.timeline-summary { font-size:11.5px; color:#587085; line-height:1.55; margin-top:.22rem; }
.source-tag { display:inline-block; margin-top:.42rem; font-size:10px; color:#5F7991; background:#F3F7FA; border-radius:5px; padding:.2rem .36rem; }

.evidence-card { background:#FFF; border:1px solid var(--border); border-left:3px solid var(--evidence-color,#176BCE); border-radius:9px; padding:.55rem .65rem; margin-bottom:.4rem; }
.evidence-title { font-size:12.5px; font-weight:720; color:var(--text); }
.evidence-detail { font-size:11.5px; line-height:1.6; color:#5E7488; margin-top:.28rem; }
.evidence-meta { font-size:10px; color:#90A0AF; margin-top:.38rem; }

.alert-box { border-radius:10px; padding:.65rem .72rem; background:#FFF8F8; border:1px solid #F2CCCC; }
.info-box { border-radius:10px; padding:.65rem .72rem; background:#F2F8FF; border:1px solid #D4E6FA; }
.safe-note { font-size:11px; color:#71869A; line-height:1.55; padding:.55rem .66rem; background:#F8FAFC; border:1px solid #E5ECF3; border-radius:8px; }
.empty-state { padding:1.4rem; text-align:center; color:var(--muted); background:#FFF; border:1px dashed #CFDAE5; border-radius:11px; }

.tool-strip { display:flex; flex-wrap:wrap; gap:6px; margin-top:.55rem; }
.tool-chip { font-size:10.5px; color:#316982; background:#EAF6F8; border:1px solid #C9E8EB; padding:.24rem .44rem; border-radius:6px; }
.arch-flow { display:flex; align-items:stretch; gap:8px; flex-wrap:wrap; }
.arch-node { flex:1; min-width:112px; text-align:center; padding:.65rem .48rem; border-radius:9px; background:#FFF; border:1px solid var(--border); }
.arch-node strong { display:block; font-size:13px; color:var(--text); }
.arch-node span { display:block; font-size:10.5px; color:var(--muted); margin-top:.25rem; }
.arch-arrow { display:flex; align-items:center; color:#8AA1B5; font-weight:800; }
.model-metric-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(155px,1fr)); gap:9px; margin:9px 0 12px; }
.model-metric { min-width:0; padding:.6rem .72rem; border-radius:10px; background:#FFF; border:1px solid var(--border); box-shadow:0 3px 10px rgba(16,42,67,.03); }
.model-metric span { display:block; color:#61788E; font-size:13px; margin-bottom:.35rem; }
.model-metric strong { display:block; color:#102A43; font-size:clamp(18px,1.8vw,26px); line-height:1.12; font-weight:520; overflow-wrap:anywhere; }

.stButton > button {
  border-radius:8px; border:1px solid #C9D8E6; font-size:12.5px; min-height:2.3rem;
  color:#234965; background:#FFF; box-shadow:none;
}
.stButton > button:hover { border-color:#4F91D8; color:#176BCE; background:#F5FAFF; }
.stButton > button[kind="primary"] { color:#FFF; background:linear-gradient(135deg,#176BCE,#1A7BE0); border-color:#176BCE; }
[data-testid="stSelectbox"] > div > div, [data-testid="stMultiSelect"] > div > div { min-height:2.2rem; border-color:#D6E1EB; border-radius:8px; }
[data-testid="stDataFrame"] { border-radius:9px; overflow:hidden; border:1px solid var(--border); }
[data-testid="stMetric"] { background:#FFF; border:1px solid var(--border); border-radius:10px; padding:.58rem .68rem; }
[data-testid="stChatMessage"] { background:#FFF; border:1px solid var(--border); border-radius:10px; padding:.52rem .62rem; margin-bottom:.48rem; }
[data-testid="stChatInput"] { border-color:#D5E1EC; }
.stTabs [data-baseweb="tab-list"] { gap:6px; border-bottom:1px solid #DCE5EF; }
.stTabs [data-baseweb="tab"] { height:38px; border-radius:7px 7px 0 0; padding:0 12px; font-size:12.5px; }
.stTabs [aria-selected="true"] { color:#176BCE; font-weight:700; background:#EDF5FF; }

@media (max-width: 1100px) {
  .block-container { padding:2rem 1rem 1.2rem; }
  .profile-strip { grid-template-columns:repeat(3,1fr); }
  .patient-row { grid-template-columns:1fr .65fr .65fr 1.6fr; }
  .patient-row > :nth-child(5), .patient-row > :nth-child(6) { display:none; }
  .arch-flow { gap:6px; }
  .arch-arrow { font-size:11px; }
}
</style>
"""


def inject_global_styles() -> None:
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)
