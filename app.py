import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
import os

# ==========================================
# ⚙️ تنظیمات اولیه صفحه و استایل
# ==========================================
st.set_page_config(page_title="داشبورد مدیریتی Redmine", layout="wide", page_icon="📊")

st.markdown("""
    <style>
    .main { background-color: #f8f9fa; }
    h1, h2, h3 { color: #2c3e50; font-family: 'Vazirmatn', sans-serif; }
    .stTabs [data-baseweb="tab-list"] { gap: 24px; }
    .stTabs [data-baseweb="tab"] {
        height: 50px;
        background-color: #ffffff;
        border-radius: 8px;
        padding: 10px 20px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }
    .stTabs [aria-selected="true"] { background-color: #e3f2fd; color: #1976d2; font-weight: bold; }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# 📥 بارگذاری داده‌ها
# ==========================================
@st.cache_data
def load_data():
    excel_path = "redmine_full_database.xlsx"
    try:
        if not os.path.exists(excel_path):
            st.error(f"فایل اکسل '{excel_path}' پیدا نشد! لطفاً آن را در مخزن گیت‌هاب قرار دهید.")
            return pd.DataFrame()
            
        df = pd.read_excel(excel_path, sheet_name="تسک‌ها")
        date_cols = ['created_on', 'updated_on', 'closed_on', 'start_date', 'due_date']
        for col in date_cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors='coerce')
        return df
    except Exception as e:
        st.error(f"خطا در خواندن فایل: {e}")
        return pd.DataFrame()

df = load_data()

if df.empty:
    st.stop()

st.title("📊 داشبورد مدیریتی پروژه (Redmine)")
st.markdown("---")

# ==========================================
# 🗂️ ساخت تب‌ها
# ==========================================
tab1, tab2, tab3 = st.tabs(["📋 ماژول ۱: جدول تسک‌ها", "⏱️ ماژول ۲: گزارش زمان‌ها", "📈 ماژول ۳: تحلیل عملکرد"])

# ------------------------------------------
# 📋 ماژول ۱
# ------------------------------------------
with tab1:
    st.subheader("جدول جامع تسک‌ها")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        filter_project = st.multiselect("فیلتر پروژه:", options=df['project_name'].dropna().unique() if 'project_name' in df.columns else [], default=None)
    with col2:
        filter_status = st.multiselect("فیلتر وضعیت:", options=df['status'].dropna().unique() if 'status' in df.columns else [], default=None)
    with col3:
        filter_assignee = st.multiselect("فیلتر مسئول:", options=df['assignee_name'].dropna().unique() if 'assignee_name' in df.columns else [], default=None)

    df_filtered = df.copy()
    if filter_project: df_filtered = df_filtered[df_filtered['project_name'].isin(filter_project)]
    if filter_status: df_filtered = df_filtered[df_filtered['status'].isin(filter_status)]
    if filter_assignee: df_filtered = df_filtered[df_filtered['assignee_name'].isin(filter_assignee)]

    # نمایش ستون‌های موجود (برای جلوگیری از خطای نبود ستون)
    display_cols = [c for c in ['id', 'subject', 'project_name', 'status', 'assignee_name', 'spent_hours', 'created_on'] if c in df_filtered.columns]
    st.dataframe(df_filtered[display_cols], use_container_width=True, hide_index=True)

# ------------------------------------------
# ⏱️ ماژول ۲
# ------------------------------------------
with tab2:
    st.subheader("گزارش ثبت زمان‌ها (Time Entries)")
    try:
        df_time = pd.read_excel("redmine_full_database.xlsx", sheet_name="ثبت زمان‌ها")
        if 'spent_on' in df_time.columns:
            df_time['spent_on'] = pd.to_datetime(df_time['spent_on'], errors='coerce')
        
        st.write(f"تعداد کل رکوردهای زمان: **{len(df_time)}**")
        
        time_cols = [c for c in ['issue_id', 'user_name', 'ساعت کارکرد', 'تاریخ ثبت', 'توضیحات'] if c in df_time.columns]
        st.dataframe(df_time[time_cols], use_container_width=True, hide_index=True)
    except Exception:
        st.warning("داده‌های زمان‌ها یافت نشد.")

# ------------------------------------------
# 📈 ماژول ۳
# ------------------------------------------
with tab3:
    st.subheader("تحلیل عمیق وضعیت تسک‌ها")
    
    time_filter = st.radio("انتخاب بازه زمانی:", options=["کل زمان‌ها", "سالانه", "ماهانه", "هفتگی", "روزانه"], horizontal=True)

    df_analysis = df.copy()
    now = pd.Timestamp.now()
    
    # بررسی وجود ستون‌های کلیدی برای جلوگیری از خطا
    if 'assignee_name' not in df_analysis.columns or 'status' not in df_analysis.columns:
        st.warning("ستون‌های مورد نیاز برای تحلیل (assignee_name, status) در فایل اکسل وجود ندارند.")
    else:
        total_tasks = df_analysis.groupby('assignee_name').size().reset_index(name='کل تسک‌ها')
        in_progress = df_analysis[df_analysis['status'].str.lower().isin(['in progress', 'new'])].groupby('assignee_name').size().reset_index(name='در جریان')
        
        if 'due_date' in df_analysis.columns:
            overdue = df_analysis[(df_analysis['status'].str.lower().isin(['in progress', 'new'])) & (df_analysis['due_date'] < now)].groupby('assignee_name').size().reset_index(name='تاخیر در جریان')
        else:
            overdue = pd.DataFrame(columns=['assignee_name', 'تاخیر در جریان'])

        done_tasks = df_analysis[df_analysis['status'].str.lower().isin(['done', 'closed'])].copy()
        done_count = done_tasks.groupby('assignee_name').size().reset_index(name='تمام شده')

        summary = total_tasks.merge(in_progress, on='assignee_name', how='left')
        summary = summary.merge(overdue, on='assignee_name', how='left')
        summary = summary.merge(done_count, on='assignee_name', how='left')
        summary = summary.fillna(0)

        fig = go.Figure(data=[
            go.Bar(name='در جریان', x=summary['assignee_name'], y=summary['در جریان'], marker_color='#42a5f5'),
            go.Bar(name='تمام شده', x=summary['assignee_name'], y=summary['تمام شده'], marker_color='#66bb6a'),
            go.Bar(name='تاخیر در جریان', x=summary['assignee_name'], y=summary['تاخیر در جریان'], marker_color='#ef5350')
        ])
        fig.update_layout(barmode='stack', title="وضعیت تسک‌ها به تفکیک افراد", height=500)
        st.plotly_chart(fig, use_container_width=True)

        st.write("### جدول جزئیات عملکرد")
        st.dataframe(summary, use_container_width=True, hide_index=True)
