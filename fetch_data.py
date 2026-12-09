import requests
import json

API_URL = "https://pm.farahushcom.ir/issues.json"
API_KEY = "8cd183b73ede33a46f83754d3e9268e7f8c08965" # کلید خود را اینجا بگذارید
OUTPUT_FILE = "data.json"

def fetch_all():
    headers = {"Accept": "application/json", "X-Redmine-API-Key": API_KEY}
    all_issues = []
    offset = 0
    while True:
        url = f"{API_URL}?status_id=*&limit=100&offset={offset}"
        response = requests.get(url, headers=headers)
        if response.status_code != 200: break
        data = response.json()
        issues = data.get("issues", [])
        if not issues: break
        all_issues.extend(issues)
        if len(issues) < 100: break
        offset += 100
    
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(all_issues, f, ensure_ascii=False, indent=2)
    print(f"تعداد {len(all_issues)} تسک در {OUTPUT_FILE} ذخیره شد.")

if __name__ == "__main__":
    fetch_all()
