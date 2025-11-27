################################################################################################################################################### 
#  This script helps clean up orphaned or unused Gateway lists in Cloudflare Zero Trust when manual deletion fails or mass removal is needed.     #
#  It safely deletes lists matching a given prefix only if not referenced in active DNS policies, preventing accidental removal of in-use rules.  #
###################################################################################################################################################
# Created by TantalusDrive (https://github.com/TantalusDrive) – Feel free to use and share!
# No official affiliation with Cloudflare or Gateway Gaurdian.
# Licensed under the MIT License (see LICENSE for details)

import requests

# - Helper Functions -
def mask_token(token):
    return '*' * len(token) if len(token) >= 4 else token

def safe_json(response):
    try:
        return response.json()
    except ValueError:
        print(f"❌ Error: Non-JSON response (status {response.status_code})")
        return {}

def truncate(text, length=200):
    return text[:length] + '...' if len(text) > length else text

# - Configuration -
print("Enter Cloudflare data:")
ACCOUNT_ID = input("Account ID: ").strip()
API_TOKEN = input("API Token: ").strip()
masked_token = mask_token(API_TOKEN)
print(f"Token entered: {masked_token}")
PREFIX = input("Prefix of lists (list names) to delete: ").strip()

# Headers
headers = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json"
}

# API URLs
url_lists = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/gateway/lists"
url_rules = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/gateway/rules"

# - Fetch Rules -
print("Checking rules in use...")
used_list_names = set()
try:
    rules_response = requests.get(url_rules, headers=headers, timeout=10)
    if rules_response.status_code == 200:
        data = safe_json(rules_response)
        for rule in data.get("result", []):
            expr = rule.get("filter", {}).get("expression", "")
            for lst_name in [n.strip("$") for n in expr.split() if n.startswith("$")]:
                used_list_names.add(lst_name)
        print(f"Found references to {len(used_list_names)} lists in rules.")
    else:
        print(f"Rules API error: {rules_response.status_code} | {truncate(rules_response.text)}")
except requests.RequestException as e:
    print(f"Error fetching rules: {e}")

# - Delete Lists with Pagination -
deleted_count = 0
page = 1
per_page = 100

print(f"Searching for lists with prefix '{PREFIX}'...")

while True:
    try:
        params = {"page": page, "per_page": per_page}
        response = requests.get(url_lists, headers=headers, params=params, timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Raw response (truncated): {truncate(response.text)}")

        if response.status_code != 200:
            print("API request failed.")
            break

        data = safe_json(response)
        lists = data.get("result", [])
        
        total_pages = data.get("result_info", {}).get("total_pages", 1)

        for lst in lists:
            if lst["name"].startswith(PREFIX):
                if lst["name"] in used_list_names:
                    print(f"⚠️  Skipped (in use): {lst['name']}")
                    continue
                list_id = lst["id"]
                url_delete = f"{url_lists}/{list_id}"
                try:
                    delete_response = requests.delete(url_delete, headers=headers, timeout=10)
                    result = safe_json(delete_response)
                    if result.get("success"):
                        print(f"✅ Deleted: {lst['name']}")
                        deleted_count += 1
                    else:
                        print(f"❌ Error with {lst['name']}: {result.get('errors')}")
                except requests.RequestException as e:
                    print(f"❌ Network error deleting {lst['name']}: {e}")

        if page >= total_pages:
            break
        page += 1
    except requests.RequestException as e:
        print(f"Error in pagination loop: {e}")
        break

print(f"✅ Deleted {deleted_count} lists with prefix '{PREFIX}'.")
input("Press ENTER to exit...")
