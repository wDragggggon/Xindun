from __future__ import annotations

import html

import streamlit as st


EVENT_COLORS = {
    "入院记录": "#176BCE", "病历记录": "#5C7CFA", "生命体征": "#16A7B7",
    "检验结果": "#8B5CF6", "心脏超声": "#D9912B", "介入治疗": "#23865B",
    "重点关注": "#D64545", "资料待核对": "#7B8DA3",
}


def render_timeline(events: list[dict], expandable: bool = True) -> None:
    if not events:
        st.markdown('<div class="empty-state">当前时间窗内暂无可用临床事件</div>', unsafe_allow_html=True)
        return
    for event in events:
        color = EVENT_COLORS.get(event["type"], "#176BCE")
        st.markdown(
            f"""
            <div class="timeline-item" style="--event-color:{color}">
              <div class="timeline-time">{html.escape(event['time'])}</div>
              <div class="timeline-rail"><div class="timeline-dot"></div></div>
              <div class="timeline-card">
                <div class="timeline-title">{html.escape(event['title'])}</div>
                <div class="timeline-summary">{html.escape(event['summary'])}</div>
                <span class="source-tag">{html.escape(event['type'])} · {html.escape(event['source'])}</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if expandable:
            with st.expander(f"查看证据 · {event['id']}"):
                st.caption(f"数据来源：{event['source']} ｜ 已转换为相对时间并隐藏直接标识")
                st.write(event["raw"])
