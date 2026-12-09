import requests
import pandas as pd
import logging
import time
import plotly.express as px
import plotly.io as pio
import os

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

BASE_DOMAIN = "https://pm.farahushcom.ir"
API_KEY = "8cd183b73ede33a46f83754d3e9268e7f8c08965"
PAGE_SIZE = 100
EXCEL_FILE = "redmine_full_database.xlsx"
HTML_FILE = "redmine_dashboard.html"

HEADERS = {
    "Accept": "application/json",
    "X-Redmine-API-Key": API_KEY
}

# ==========================================
# بخش ۱: توابع دریافت داده (مثل قبل)
# ==========================================
def fetch_issues():
    all_issues = []
    offset = 0
    logger.info("شروع دریافت تمام تسک‌ها...")
    while True:
        params = {"limit": PAGE_SIZE, "offset": offset, "status_id": "*"}
        try:
            response = requests.get(f"{BASE_DOMAIN}/issues.json", headers=HEADERS, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()
            items = data.get("issues", [])
            if not items: break
            all_issues.extend(items)
            if len(items) < PAGE_SIZE: break
            offset += PAGE_SIZE
            time.sleep(0.3)
        except Exception as e:
            logger.error(f"خطا: {e}")
            break
    return all_issues

def fetch_other_data(endpoint, root_key):
    all_data = []
    offset = 0
    logger.info(f"در حال دریافت داده از {endpoint} ...")
    while True:
        params = {"limit": PAGE_SIZE, "offset": offset}
        try:
            response = requests.get(f"{BASE_DOMAIN}/{endpoint}", headers=HEADERS, params=params, timeout=15)
            if response.status_code in [403, 404]: break
            response.raise_for_status()
            data = response.json()
            items = data.get(root_key, [])
            if not items: break
            all_data.extend(items)
            if len(items) < PAGE_SIZE: break
            offset += PAGE_SIZE
            time.sleep(0.3)
        except Exception as e:
            logger.error(f"خطا در {endpoint}: {e}")
            break
    return all_data

def parse_custom_fields(cf_list):
    if not isinstance(cf_list, list): return {}
    result = {}
    for item in cf_list:
        if isinstance(item, dict) and 'name' in item:
            val = item.get('value')
            if isinstance(val, list): val = ", ".join(str(v) for v in val)
            elif val is None: val = ""
            result[item['name']] = val
    return result

# ==========================================
# بخش ۲: پاکسازی داده‌ها
# ==========================================
def clean_issues(df):
    if df.empty: return df
    
    if 'project' in df.columns:
        df['project_id'] = df['project'].apply(lambda x: x.get('id') if isinstance(x, dict) else x)
        df['project_name'] = df['project'].apply(lambda x: x.get('name') if isinstance(x, dict) else x)
        df.drop(columns=['project'], inplace=True)

    if 'assigned_to' in df.columns:
        df['assignee_id'] = df['assigned_to'].apply(lambda x: x.get('id') if isinstance(x, dict) else x)
        df['assignee_name'] = df['assigned_to'].apply(lambda x: x.get('name') if isinstance(x, dict) else x)
        df.drop(columns=['assigned_to'], inplace=True)

    if 'author' in df.columns:
        df['author_id'] = df['author'].apply(lambda x: x.get('id') if isinstance(x, dict) else x)
        df['author_name'] = df['author'].apply(lambda x: x.get('name') if isinstance(x, dict) else x)
        df.drop(columns=['author'], inplace=True)

    other_dict_cols = ['tracker', 'status', 'priority', 'category']
    for col in other_dict_cols:
        if col in df.columns:
            df[col] = df[col].apply(lambda x: x.get('name') if isinstance(x, dict) else x)

    if 'custom_fields' in df.columns:
        cf_df = df['custom_fields'].apply(lambda x: pd.Series(parse_custom_fields(x)))
        df = pd.concat([df.drop('custom_fields', axis=1), cf_df], axis=1)
        df = df.fillna("")
        
    return df

# ==========================================
# بخش ۳: ساخت داشبورد HTML با Plotly
# ==========================================
def create_html_dashboard(df_issues):
    logger.info("در حال ساخت داشبورد HTML...")
    
    # فونت فارسی برای نمودارها
    pio.templates.default = "plotly_white"
    
    # ۱. نمودار میله‌ای: زمان صرف شده به تفکیک پروژه
    if 'project_name' in df_issues.columns and 'spent_hours' in df_issues.columns:
        df_proj = df_issues.groupby('project_name')['spent_hours'].sum().reset_index()
        fig1 = px.bar(df_proj, x='project_name', y='spent_hours', 
                      title='مجموع زمان صرف شده به تفکیک پروژه',
                      labels={'project_name': 'پروژه', 'spent_hours': 'ساعت کارکرد'},
                      color='project_name')
    else:
        fig1 = None

    # ۲. نمودار دایره‌ای: توزیع وضعیت تسک‌ها
    if 'status' in df_issues.columns:
        df_status = df_issues['status'].value_counts().reset_index()
        df_status.columns = ['status', 'count']
        fig2 = px.pie(df_status, names='status', values='count', 
                      title='توزیع وضعیت تسک‌ها',
                      hole=0.4) # دونات چارت
    else:
        fig2 = None

    # ۳. نمودار میله‌ای: ۱۰ فرد برتر بر اساس زمان صرف شده
    if 'assignee_name' in df_issues.columns and 'spent_hours' in df_issues.columns:
        df_assignee = df_issues.groupby('assignee_name')['spent_hours'].sum().nlargest(10).reset_index()
        fig3 = px.bar(df_assignee, x='spent_hours', y='assignee_name', orientation='h',
                      title='۱۰ فرد برتر بر اساس زمان صرف شده',
                      labels={'assignee_name': 'فرد', 'spent_hours': 'ساعت کارکرد'},
                      color='spent_hours', color_continuous_scale='Viridis')
        fig3.update_layout(yaxis={'categoryorder':'total ascending'})
    else:
        fig3 = None

    # ۴. نمودار پراکندگی: مقایسه زمان تخمینی و واقعی
    if 'estimated_hours' in df_issues.columns and 'spent_hours' in df_issues.columns:
        fig4 = px.scatter(df_issues, x='estimated_hours', y='spent_hours', 
                          color='status', hover_data=['subject'],
                          title='مقایسه زمان تخمینی و واقعی صرف شده',
                          labels={'estimated_hours': 'زمان تخمینی', 'spent_hours': 'زمان واقعی'})
    else:
        fig4 = None

    # تبدیل نمودارها به HTML
    html_parts = []
    html_parts.append("""
    <!DOCTYPE html>
    <html lang="fa" dir="rtl">
    <head>
        <meta charset="UTF-8">
        <title>داشبورد مدیریتی Redmine</title>
        <link href="https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;700&display=swap" rel="stylesheet">
        <style>
            body { font-family: 'Vazirmatn', sans-serif; background-color: #f4f7f6; margin: 0; padding: 20px; }
            h1 { text-align: center; color: #2c3e50; }
            .grid-container { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
            .card { background: white; border-radius: 10px; padding: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
            .full-width { grid-column: 1 / -1; }
            @media (max-width: 768px) { .grid-container { grid-template-columns: 1fr; } }
        </style>
    </head>
    <body>
        <h1>📊 داشبورد مدیریتی Redmine</h1>
        <div class="grid-container">
    """)

    # اضافه کردن هر نمودار به یک کارت
    for i, fig in enumerate([fig1, fig2, fig3, fig4]):
        if fig is not None:
            # تنظیمات ظاهری نمودارها برای خوانایی بهتر
            fig.update_layout(font=dict(family="Vazirmatn, Tahoma", size=14), margin=dict(l=20, r=20, t=50, b=20))
            div_class = "card full-width" if i in [3] else "card" # نمودار چهارم تمام عرض باشد
            html_parts.append(f'<div class="{div_class}">')
            html_parts.append(fig.to_html(full_html=False, include_plotlyjs='cdn'))
            html_parts.append('</div>')

    html_parts.append("""
        </div>
    </body>
    </html>
    """)

    # ذخیره فایل HTML
    with open(HTML_FILE, 'w', encoding='utf-8') as f:
        f.write("\n".join(html_parts))
        
    logger.info(f"✅ داشبورد HTML با موفقیت در {HTML_FILE} ذخیره شد.")

# ==========================================
# تابع اصلی اجرا
# ==========================================
def main():
    # مرحله ۱: دریافت داده‌ها
    issues_data = fetch_issues()
    if not issues_data:
        logger.error("داده‌ای دریافت نشد.")
        return

    df_issues = pd.DataFrame(issues_data)
    df_issues = clean_issues(df_issues)
    
    # تبدیل ساعت‌ها به عدد برای تحلیل
    if 'spent_hours' in df_issues.columns:
        df_issues['spent_hours'] = pd.to_numeric(df_issues['spent_hours'], errors='coerce').fillna(0)
    if 'estimated_hours' in df_issues.columns:
        df_issues['estimated_hours'] = pd.to_numeric(df_issues['estimated_hours'], errors='coerce').fillna(0)

    # ذخیره در اکسل
    with pd.ExcelWriter(EXCEL_FILE, engine='openpyxl') as writer:
        df_issues.to_excel(writer, sheet_name="تسک‌ها", index=False)
        
        projects_data = fetch_other_data("projects.json", "projects")
        if projects_data:
            pd.DataFrame(projects_data).to_excel(writer, sheet_name="پروژه‌ها", index=False)
            
        users_data = fetch_other_data("users.json", "users")
        if users_data:
            pd.DataFrame(users_data).to_excel(writer, sheet_name="کاربران", index=False)
            
        time_data = fetch_other_data("time_entries.json", "time_entries")
        if time_data:
            df_time = pd.DataFrame(time_data)
            if 'issue' in df_time.columns:
                df_time['issue_id'] = df_time['issue'].apply(lambda x: x.get('id') if isinstance(x, dict) else x)
            df_time.to_excel(writer, sheet_name="ثبت زمان‌ها", index=False)

    logger.info(f"✅ فایل اکسل در {EXCEL_FILE} ذخیره شد.")

    # مرحله ۲: ساخت داشبورد HTML
    create_html_dashboard(df_issues)

if __name__ == "__main__":
    main()