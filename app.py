import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
import subprocess
import sys
sys.path.append(r"C:\StreamlitStandalone\Libs")

# ==========================================
# ⚙️ تنظیمات اولیه صفحه و استایل (UI مدرن)
# ==========================================
st.set_page_config(page_title="داشبورد Redmine", layout="wide", page_icon="📊")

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
    try:
        df = pd.read_excel("redmine_full_database.xlsx", sheet_name="تسک‌ها")
        date_cols = ['created_on', 'updated_on', 'closed_on', 'start_date', 'due_date']
        for col in date_cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors='coerce')
        return df
    except Exception as e:
        st.error(f"خطا در خواندن فایل اکسل. لطفاً ابتدا داده‌ها را به‌روزرسانی کنید. جزئیات: {e}")
        return pd.DataFrame()

# ==========================================
# 🔄 دکمه به‌روزرسانی داده‌ها در نوار کناری
# ==========================================
with st.sidebar:
    st.header("⚙️ تنظیمات")
    if st.button("🔄 به‌روزرسانی داده‌ها از Redmine", use_container_width=True):
        with st.spinner("در حال دریافت داده از سرور..."):
            result = subprocess.run(["python", "extract_data.py"], capture_output=True, text=True)
            if result.returncode == 0:
                st.success("داده‌ها با موفقیت آپدیت شدند!")
                st.cache_data.clear()
                st.rerun()
            else:
                st.error(f"خطا در دریافت داده‌ها: {result.stderr}")

# ==========================================
# 📊 بدنه اصلی داشبورد
# ==========================================
df = load_data()

if df.empty:
    st.stop()

st.title("📊 داشبورد مدیریتی پروژه (Redmine)")
st.markdown("---")

# ساخت تب‌ها
tab1, tab2, tab3 = st.tabs(["📋 ماژول ۱: جدول تسک‌ها", "⏱️ ماژول ۲: گزارش زمان‌ها", "📈 ماژول ۳: تحلیل عملکرد"])

# ------------------------------------------
# 📋 ماژول ۱: جدول تسک‌ها
# ------------------------------------------
with tab1:
    st.subheader("جدول جامع تسک‌ها")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        filter_project = st.multiselect("فیلتر پروژه:", options=df['project_name'].dropna().unique(), default=None)
    with col2:
        filter_status = st.multiselect("فیلتر وضعیت:", options=df['status'].dropna().unique(), default=None)
    with col3:
        filter_assignee = st.multiselect("فیلتر مسئول:", options=df['assignee_name'].dropna().unique(), default=None)

    df_filtered = df.copy()
    if filter_project: df_filtered = df_filtered[df_filtered['project_name'].isin(filter_project)]
    if filter_status: df_filtered = df_filtered[df_filtered['status'].isin(filter_status)]
    if filter_assignee: df_filtered = df_filtered[df_filtered['assignee_name'].isin(filter_assignee)]

    st.dataframe(df_filtered[['id', 'subject', 'project_name', 'status', 'assignee_name', 'spent_hours', 'created_on']], use_container_width=True, hide_index=True)

# ------------------------------------------
# ⏱️ ماژول ۲: گزارش زمان‌ها
# ------------------------------------------
with tab2:
    st.subheader("گزارش ثبت زمان‌ها (Time Entries)")
    try:
        df_time = pd.read_excel("redmine_full_database.xlsx", sheet_name="ثبت زمان‌ها")
        df_time['spent_on'] = pd.to_datetime(df_time['spent_on'], errors='coerce')
        st.write(f"تعداد کل رکوردهای زمان: **{len(df_time)}**")
        st.dataframe(df_time[['issue_id', 'user_name', 'ساعت کارکرد', 'تاریخ ثبت', 'توضیحات']], use_container_width=True, hide_index=True)
    except:
        st.warning("داده‌های زمان‌ها یافت نشد.")

# ------------------------------------------
# 📈 ماژول ۳: تحلیل عملکرد و تاریخ‌ها
# ------------------------------------------
with tab3:
    st.subheader("تحلیل عمیق وضعیت تسک‌ها")
    
    time_filter = st.radio("انتخاب بازه زمانی:", options=["کل زمان‌ها", "سالانه", "ماهانه", "هفتگی", "روزانه"], horizontal=True)

    df_analysis = df.copy()
    now = pd.Timestamp.now()
    
    total_tasks = df_analysis.groupby('assignee_name').size().reset_index(name='کل تسک‌ها')
    in_progress = df_analysis[df_analysis['status'].str.lower().isin(['in progress', 'new'])].groupby('assignee_name').size().reset_index(name='در جریان')
    overdue = df_analysis[(df_analysis['status'].str.lower().isin(['in progress', 'new'])) & (df_analysis['due_date'] < now)].groupby('assignee_name').size().reset_index(name='تاخیر در جریان')
    
    done_tasks = df_analysis[df_analysis['status'].str.lower().isin(['done', 'closed'])].copy()
    done_count = done_tasks.groupby('assignee_name').size().reset_index(name='تمام شده')

    if not done_tasks.empty:
        done_tasks['diff_days'] = (done_tasks['closed_on'] - done_tasks['due_date']).dt.days
        early = done_tasks[done_tasks['diff_days'] < 0].groupby('assignee_name').size().reset_index(name='زودتر از موعد')
        late = done_tasks[done_tasks['diff_days'] > 0].groupby('assignee_name').size().reset_index(name='با تاخیر')
        on_time = done_tasks[done_tasks['diff_days'] == 0].groupby('assignee_name').size().reset_index(name='به موقع')
    else:
        early = late = on_time = pd.DataFrame()

    summary = total_tasks.merge(in_progress, on='assignee_name', how='left')
    summary = summary.merge(overdue, on='assignee_name', how='left')
    summary = summary.merge(done_count, on='assignee_name', how='left')
    
    if not early.empty:
        summary = summary.merge(early, on='assignee_name', how='left')
        summary = summary.merge(late, on='assignee_name', how='left')
        summary = summary.merge(on_time, on='assignee_name', how='left')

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