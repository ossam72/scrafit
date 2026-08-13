import requests

PHONE_ID = "1305092482684116"
TOKEN = "EAAYW0oLCkJsBSGHGkQ5Crg9fFRe1rzgRlRBInFYTRtFgGLEHZARSVLLFpwjfasZAsL8CKZCNeu0e92pXuY6hE7T0OwSZANEUkIZB2dbj4okhLL5eni42QVZAQ04waaSL4IxldZAENACQgYXTM6wUpgPaTi7V1J2rtSZCpy1GsN9JYNpVfxHzU07FiqS5NVM3lCOdYwZDZD"
FLOW_ID = "1728533391761474" # ton polyraaga_commande_v1 Draft
TO = "22672805327" # numéro test Ossam Bangre

url = f"https://graph.facebook.com/v20.0/{PHONE_ID}/messages"
headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

payload = {
  "messaging_product": "whatsapp",
  "to": TO,
  "type": "interactive",
  "interactive": {
    "type": "flow",
    "header": {"type": "text", "text": "Commander Polyraaga"},
    "body": {"text": "Finalise ta commande en 1 clic"},
    "footer": {"text": "Polyraaga OS"},
    "action": {
      "name": "flow",
      "parameters": {
        "flow_message_version": "3",
        "flow_id": FLOW_ID,
        "flow_cta": "Commander",
        "flow_action": "navigate",
        "flow_token": "test_mvp_123",
        "flow_action_payload": {
          "screen": "PRODUCT",
          "data": {
            "product_id": "prod_1",
            "product_name": "T-shirt Polyraaga",
            "price": "5000"
          }
        }
      }
    }
  }
}

r = requests.post(url, headers=headers, json=payload)
print(r.status_code, r.text)