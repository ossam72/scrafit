import requests, pathlib
TOKEN = "EAAYW0oLCkJsBSGHGkQ5Crg9fFRe1rzgRlRBInFYTRtFgGLEHZARSVLLFpwjfasZAsL8CKZCNeu0e92pXuY6hE7T0OwSZANEUkIZB2dbj4okhLL5eni42QVZAQ04waaSL4IxldZAENACQgYXTM6wUpgPaTi7V1J2rtSZCpy1GsN9JYNpVfxHzU07FiqS5NVM3lCOdYwZDZD"
WABA_ID = "2866515547031537"

# 1. Liste les numéros
r = requests.get(f"https://graph.facebook.com/v22.0/{WABA_ID}/phone_numbers?access_token={TOKEN}")
print(r.text)

# 2. Upload sur chaque numéro
public_key = pathlib.Path("public_key.pem").read_text()
import json
data = r.json()
for num in data.get("data", []):
    phone_id = num["id"]
    print(f"\n--- Upload vers phone {phone_id} ({num.get('display_phone_number')}) ---")
    r2 = requests.post(
        f"https://graph.facebook.com/v22.0/{phone_id}/whatsapp_business_encryption",
        data={"access_token": TOKEN, "business_public_key": public_key}
    )
    print(r2.status_code, r2.text)