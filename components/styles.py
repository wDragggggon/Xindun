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
[data-testid="stHeader"] { height:2.75rem; background: rgba(244,247,251,.96); backdrop-filter: blur(10px); }
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] { display:none !important; }
#MainMenu, footer { visibility: hidden; }
.block-container { padding: 3.15rem 1.5rem 1.5rem; max-width: 1520px; }
.block-container > [data-testid="stVerticalBlock"] { gap:.82rem; }
[data-testid="stHorizontalBlock"] { gap:.75rem; }
[data-testid="stWidgetLabel"] p { font-size:12.5px; color:#526A80; }
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p { font-size:13.5px; line-height:1.6; }

.st-key-top_navigation {
  position:sticky; top:2.75rem; z-index:990;
  margin:-.4rem -1.5rem .85rem; padding:.52rem 1.5rem .56rem;
  background:rgba(244,247,251,.96); border-bottom:1px solid rgba(220,229,239,.72);
  box-shadow:none; backdrop-filter:blur(12px);
}
.st-key-top_navigation [data-testid="stHorizontalBlock"] { align-items:center; gap:.7rem; }
.st-key-top_navigation [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child {
  flex:0 0 195px !important; width:195px !important;
}
.st-key-top_navigation [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:last-child {
  flex:1 1 auto !important; width:auto !important;
}
.st-key-top_navigation [data-testid="stMarkdownContainer"] p { margin-bottom:0; }
.st-key-top_navigation .st-key-top_nav_page { display:flex; justify-content:flex-end; }
.st-key-top_navigation .st-key-top_nav_page button {
  min-height:2.34rem; padding:.42rem .75rem; white-space:nowrap;
  color:#506980; background:rgba(255,255,255,.78); border-color:#D7E1EB;
  font-size:13.5px; font-weight:660; letter-spacing:.015em;
  transition:background .18s ease, color .18s ease, border-color .18s ease, box-shadow .18s ease;
}
.st-key-top_navigation .st-key-top_nav_page button:hover {
  color:#176BCE; background:#FFFFFF; border-color:#AFC7DE;
}
.st-key-top_navigation .st-key-top_nav_page button[aria-checked="true"],
.st-key-top_navigation .st-key-top_nav_page button[aria-pressed="true"] {
  color:#FFF; background:linear-gradient(135deg,#176BCE 0%,#168EA5 100%);
  border-color:#176BCE; box-shadow:0 3px 9px rgba(23,107,206,.17);
}
.st-key-top_navigation .st-key-top_nav_page button:focus-visible {
  outline:2px solid rgba(23,107,206,.32); outline-offset:2px;
}
.top-brand-wrap { display:flex; align-items:center; gap:.46rem; }
.brand-mark {
  flex:0 0 auto; width:32px; height:32px; border-radius:9px;
  display: inline-flex; align-items: center; justify-content: center;
  color:white; font-size:17px; font-weight:780;
  background: linear-gradient(135deg, #2477E5, #14B8A6);
  box-shadow:0 3px 9px rgba(22,119,255,.17);
}
.top-brand-name { font-size:17px; font-weight:750; letter-spacing:.015em; color:var(--text); line-height:1.12; }
.top-brand-sub { margin-top:.1rem; font-size:9px; color:#7890A5; letter-spacing:.015em; }

.page-header {
  display:flex; justify-content:space-between; align-items:flex-start; gap:24px;
  margin: 0 0 .82rem;
}
.page-title { font-size: 27px; font-weight: 740; letter-spacing: -.025em; color:var(--text); line-height:1.15; }
.header-meta { display:flex; align-items:center; justify-content:flex-end; gap:6px; flex-wrap:wrap; padding-top:.05rem; }
.meta-pill { padding:.32rem .54rem; border-radius:999px; font-size:10.5px; color:#49647C; background:#FFF; border:1px solid var(--border); }

.page-indicator { padding:.55rem 0; color:#526A80; font-size:12px; font-weight:700; text-align:center; }

.xd-card {
  background:var(--card); border:1px solid var(--border); border-radius:11px;
  box-shadow:0 4px 14px rgba(16,42,67,.04); padding:.78rem .85rem;
}
.xd-card-title { font-size:13px; font-weight:700; color:var(--text); }
.xd-card-sub { font-size:12px; color:var(--muted); margin-top:.18rem; }
.section-head { display:flex; justify-content:space-between; align-items:center; margin:.1rem 0 .45rem; }
.section-title { font-size:17px; font-weight:720; color:var(--text); }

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
/* 辅助诊断 */
.st-key-agent_left_panel {
  height:calc(100vh - 205px) !important;
  height:calc(100dvh - 205px) !important;
  min-height:500px; max-height:none !important; overflow-y:auto;
  background:linear-gradient(180deg,#F9FBFD 0%,#F5F8FB 100%);
  border-color:#D9E4EE !important; border-radius:14px !important;
  box-shadow:0 6px 20px rgba(16,42,67,.045);
}
.agent-panel-title { font-size:17px; font-weight:740; color:var(--text); line-height:1.2; }
.agent-panel-sub { margin:.2rem 0 .7rem; font-size:11.5px; color:#7890A5; }
.st-key-agent_left_panel [data-testid="stTextInput"] input,
.st-key-agent_left_panel [data-testid="stSelectbox"] > div > div {
  background:#FFF; border-color:#D5E1EB;
}
.agent-context-card {
  margin:.2rem 0 .78rem; padding:.76rem .78rem; background:#FFF;
  border:1px solid #DCE6EF; border-radius:12px;
  box-shadow:0 3px 12px rgba(16,42,67,.035);
}
.agent-context-kicker {
  color:#71879B; font-size:10.5px; font-weight:700; letter-spacing:.06em;
}
.agent-context-title {
  margin-top:.25rem; color:#164F82; font-size:14.5px; font-weight:760;
  line-height:1.35; overflow-wrap:anywhere;
}
.agent-context-sub { margin-top:.12rem; color:#7D91A4; font-size:11px; }
.agent-diagnosis {
  margin-top:.34rem; color:#496276; font-size:11.5px; line-height:1.5;
  display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:3; overflow:hidden;
}
.agent-fact-grid {
  display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:7px;
  margin-top:.68rem;
}
.agent-fact {
  min-width:0; padding:.5rem .52rem; background:#F6F9FC;
  border:1px solid #E5ECF3; border-radius:8px;
}
.agent-fact-label { color:#8193A4; font-size:10px; }
.agent-fact-value {
  margin-top:.18rem; color:#243F58; font-size:11.5px; font-weight:680;
  line-height:1.35; overflow-wrap:anywhere;
}
.agent-history-head {
  display:flex; align-items:center; justify-content:space-between;
  margin:.08rem 0 .42rem; color:#38546B; font-size:12px; font-weight:720;
}
.agent-history-head span:last-child { color:#8A9AAA; font-size:10.5px; font-weight:600; }
.agent-history-empty {
  padding:1.15rem .7rem; color:#8A9AAA; font-size:11px; text-align:center;
  border:1px dashed #D7E2EB; border-radius:9px; background:rgba(255,255,255,.64);
}
.agent-history-item {
  display:grid; grid-template-columns:22px minmax(0,1fr); gap:7px; align-items:start;
  padding:.48rem .5rem; margin-bottom:5px; color:#4C6478; font-size:11px;
  line-height:1.42; background:#FFF; border:1px solid #E3EAF1; border-radius:8px;
}
.agent-history-icon {
  width:20px; height:20px; display:flex; align-items:center; justify-content:center;
  color:#176BCE; font-size:9.5px; font-weight:760; background:#EDF5FF; border-radius:6px;
}
.st-key-agent_chat_panel {
  min-width:0;
  min-height:calc(100vh - 205px);
  min-height:calc(100dvh - 205px);
}
.agent-chat-head {
  min-height:46px; display:flex; align-items:center; justify-content:space-between;
  gap:14px; padding:.06rem .1rem .55rem;
}
.agent-chat-title { color:var(--text); font-size:17px; font-weight:740; }
.agent-chat-sub {
  max-width:680px; margin-top:.12rem; color:#7B8FA2; font-size:11px;
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis;
}
.agent-chat-count {
  flex:0 0 auto; padding:.28rem .52rem; color:#58738A; font-size:10.5px;
  background:#F3F7FA; border:1px solid #DEE7EF; border-radius:999px;
}
.st-key-agent_messages {
  height:calc(100vh - 330px) !important;
  height:calc(100dvh - 330px) !important;
  min-height:375px; max-height:none !important; overflow-y:auto;
  background:#FFF; border-color:#D9E4EE !important; border-radius:14px !important;
  box-shadow:0 6px 20px rgba(16,42,67,.045);
}
.st-key-agent_messages [data-testid="stChatMessage"] {
  width:100%; padding:.28rem .15rem; margin:0 0 .42rem;
  background:transparent; border:0; border-radius:0; box-shadow:none;
}
.st-key-agent_messages [data-testid="stChatMessage"][aria-label="Chat message from assistant"] {
  display:flex !important; flex-direction:row !important;
  align-items:flex-start; justify-content:flex-start !important;
  padding-left:0; padding-right:4rem;
}
.st-key-agent_messages [data-testid="stChatMessage"] [data-testid="stChatMessageContent"] {
  flex:1 1 auto; width:82%; min-width:0; max-width:82%; padding:.68rem .8rem;
  border:1px solid #E0E8F0; border-radius:14px; box-shadow:0 2px 8px rgba(16,42,67,.035);
}
.st-key-agent_messages [data-testid="stChatMessage"][aria-label="Chat message from assistant"] [data-testid="stChatMessageContent"] {
  margin-left:0; margin-right:auto; background:#F6F8FB;
  border-radius:14px 14px 14px 4px;
}
.st-key-agent_messages [data-testid="stChatMessage"][aria-label="Chat message from assistant"] [data-testid*="stChatMessageAvatar"] {
  flex:0 0 32px; margin-left:0 !important; margin-right:.52rem !important;
}
.st-key-agent_messages [data-testid="stChatMessage"] p {
  color:#304B62; font-size:13px; line-height:1.65;
}
.st-key-agent_messages [data-testid="stStatusWidget"],
.st-key-agent_messages [data-testid="stExpander"] {
  width:100%; margin:.08rem 0 .62rem; background:transparent;
  border:0; border-radius:8px;
  box-shadow:none;
}
.st-key-agent_messages [data-testid="stStatusWidget"] summary,
.st-key-agent_messages [data-testid="stExpander"] summary {
  min-height:32px; padding:.16rem .1rem;
  color:#4A5966; font-size:12px; font-weight:650;
}
.st-key-agent_messages [data-testid="stStatusWidget"] p,
.st-key-agent_messages [data-testid="stExpander"] p,
.st-key-agent_messages [data-testid="stExpander"] li {
  color:#52616E; font-size:11.5px; line-height:1.58;
}
.reasoning-timeline {
  position:relative; margin:.2rem .15rem .05rem; padding:.12rem 0;
}
.reasoning-step {
  position:relative; min-height:30px; padding:0 0 1rem 1.55rem;
}
.reasoning-step:last-child { padding-bottom:.18rem; }
.reasoning-step::before {
  content:""; position:absolute; left:.24rem; top:.42rem; z-index:2;
  width:7px; height:7px; border-radius:50%; background:#7E8A95;
  box-shadow:0 0 0 3px #FFF;
}
.reasoning-step::after {
  content:""; position:absolute; left:.425rem; top:.94rem; bottom:-.12rem;
  width:1px; background:#D9E0E6;
}
.reasoning-step:last-child::after { display:none; }
.reasoning-step.is-error::before { background:#C94E4E; }
.reasoning-title {
  color:#384651; font-size:12px; font-weight:670; line-height:1.45;
}
.reasoning-detail {
  max-width:650px; margin-top:.22rem; color:#697782; font-size:11.5px;
  line-height:1.62; white-space:normal; overflow-wrap:anywhere;
}
.reasoning-analysis {
  max-width:690px; margin-top:.38rem; display:grid; gap:.38rem;
}
.reasoning-analysis-item {
  display:grid; grid-template-columns:62px minmax(0,1fr); gap:.55rem;
  padding:.48rem .58rem; background:#F7F9FB; border:1px solid #E2E8ED;
  border-radius:7px;
}
.reasoning-analysis-label {
  color:#315E82; font-size:10.5px; font-weight:720; line-height:1.55;
}
.reasoning-analysis-text {
  color:#536574; font-size:11.5px; line-height:1.62; overflow-wrap:anywhere;
}
.agent-user-message {
  width:100%; display:flex; align-items:flex-start; justify-content:flex-end;
  gap:.52rem; margin:0 0 .7rem; padding:.28rem .05rem .28rem 4rem;
}
.agent-user-bubble {
  max-width:76%; padding:.68rem .82rem; color:#FFF; font-size:13px;
  line-height:1.65; overflow-wrap:anywhere; background:linear-gradient(135deg,#2477E5,#176BCE);
  border:1px solid #176BCE; border-radius:14px 14px 4px 14px;
  box-shadow:0 2px 8px rgba(23,107,206,.12);
}
.agent-user-avatar {
  flex:0 0 32px; width:32px; height:32px; display:flex; align-items:center;
  justify-content:center; color:#FFF; font-size:11px; font-weight:760;
  background:#2E6DA9; border-radius:50%; box-shadow:0 2px 7px rgba(16,42,67,.12);
}
.agent-chat-empty { padding:4.4rem 1rem 1.5rem; text-align:center; }
.agent-chat-empty-icon {
  width:42px; height:42px; display:flex; align-items:center; justify-content:center;
  margin:0 auto .7rem; color:#FFF; font-size:16px; font-weight:760;
  background:linear-gradient(135deg,#2477E5,#16A7B7); border-radius:13px;
  box-shadow:0 5px 14px rgba(23,107,206,.18);
}
.agent-chat-empty-title { color:#193B57; font-size:17px; font-weight:740; }
.agent-chat-empty-sub { margin:.24rem 0 1rem; color:#7B8FA2; font-size:11.5px; }
.st-key-agent_messages .stButton > button {
  justify-content:flex-start; min-height:2.45rem; padding:.5rem .65rem;
  color:#35546C; background:#FFF; border-color:#DCE6EF;
}
.st-key-agent_messages .stButton > button:hover {
  color:#176BCE; background:#F5FAFF; border-color:#AFC9E0;
}
.st-key-agent_input {
  position:sticky; bottom:.65rem; z-index:20; margin-top:.58rem; padding:.42rem .48rem;
  background:rgba(255,255,255,.96); border:1px solid #D7E3ED; border-radius:14px;
  box-shadow:0 8px 24px rgba(16,42,67,.09); backdrop-filter:blur(10px);
}
.st-key-agent_input [data-testid="stChatInput"] {
  border-color:transparent; border-radius:10px; box-shadow:none;
}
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
.st-key-cohort_table_page [data-testid="stPagination"] > div { margin-left:auto; }
[data-testid="stMetric"] { background:#FFF; border:1px solid var(--border); border-radius:10px; padding:.58rem .68rem; }
[data-testid="stChatMessage"] { background:#FFF; border:1px solid var(--border); border-radius:10px; padding:.52rem .62rem; margin-bottom:.48rem; }
[data-testid="stChatInput"] { border-color:#D5E1EC; }
.stTabs [data-baseweb="tab-list"] { gap:6px; border-bottom:1px solid #DCE5EF; }
.stTabs [data-baseweb="tab"] { height:38px; border-radius:7px 7px 0 0; padding:0 12px; font-size:12.5px; }
.stTabs [aria-selected="true"] { color:#176BCE; font-weight:700; background:#EDF5FF; }

@media (max-width: 1100px) {
  .block-container { padding:3.15rem 1rem 1.2rem; }
  .profile-strip { grid-template-columns:repeat(3,1fr); }
  .patient-row { grid-template-columns:1fr .65fr .65fr 1.6fr; }
  .patient-row > :nth-child(5), .patient-row > :nth-child(6) { display:none; }
  .arch-flow { gap:6px; }
  .arch-arrow { font-size:11px; }
}
@media (max-width: 760px) {
  .st-key-top_navigation { margin:-.4rem -1rem .75rem; padding:.55rem 1rem .62rem; }
  .st-key-top_navigation [data-testid="stHorizontalBlock"] { flex-direction:column; gap:.45rem; }
  .st-key-top_navigation [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    width:100% !important; flex:1 1 100% !important;
  }
  .st-key-top_navigation .st-key-top_nav_page {
    justify-content:flex-start; overflow-x:auto; padding-bottom:.12rem;
  }
  .st-key-top_navigation .st-key-top_nav_page button { padding:.38rem .58rem; font-size:12px; }
  .st-key-agent_left_panel { height:auto !important; min-height:0; max-height:none !important; }
  .agent-chat-empty { padding:2.4rem .6rem 1rem; }
  .agent-fact-grid { grid-template-columns:1fr; }
  .st-key-agent_chat_panel { min-height:auto; }
  .st-key-agent_messages { height:55dvh !important; min-height:360px; }
  .st-key-agent_messages [data-testid="stChatMessage"] [data-testid="stChatMessageContent"] { max-width:88%; }
  .st-key-agent_messages [data-testid="stChatMessage"][aria-label="Chat message from assistant"] { padding-right:1rem; }
  .agent-user-message { padding-left:1rem; }
  .agent-user-bubble { max-width:84%; }
}
</style>
"""


def inject_global_styles() -> None:
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)
