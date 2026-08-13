import streamlit as st
import psycopg2
import requests
from datetime import datetime

# Configuration de la page Streamlit
st.set_page_config(page_title="POLYRAAGA - Hub 19 Équipiers", layout="wide")
st.title("🌟 POLYRAAGA - Gestion des Sessions Humaines")

# Remplacer par vos accès Meta WhatsApp et DB
WHATSAPP_TOKEN = "VOTRE_TOKEN_META_WHATSAPP"
PHONE_NUMBER_ID = "VOTRE_PHONE_NUMBER_ID"
DB_CONFIG = {
    "dbname": "scrafit_db",
    "user": "scrafit_user",
    "password": "scrafit_pass",
    "host": "127.0.0.1",
    "port": "5432",
}

# Fonction pour exécuter des requêtes SQL
def run_query(query, params=(), is_select=True):
    conn = psycopg2.connect(**DB_CONFIG)
    conn.set_client_encoding('UTF8') 
    cur = conn.cursor()
    cur.execute(query, params)
    data = cur.fetchall() if is_select else None
    conn.commit()
    cur.close()
    conn.close()
    return data

# Fonction pour envoyer un message WhatsApp via l'API Meta
def send_whatsapp_message(to_number, text):
    url = f"https://facebook.com{PHONE_NUMBER_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}
    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"body": text}
    }
    response = requests.post(url, json=payload, headers=headers)
    return response.status_code == 200

# --- INTERFACE GRAPHIQUE ---

# 1. Barre latérale : Identification de l'équipier parmi les 19
st.sidebar.header("👤 Connexion Équipier")
agent_id = st.sidebar.number_input("Entrez votre ID d'agent (1 à 19) :", min_value=1, max_value=19, value=1)

# 2. Récupérer les clients en attente d'un humain
# Note : adapter le nom de la table selon votre app Django (ex: users_whatsappsession)
query_sessions = """
    SELECT whatsapp_number, assigned_agent_id, last_interaction 
    FROM users_whatsappsession 
    WHERE current_mode = 'HUMAN' 
    ORDER BY last_interaction DESC
"""
sessions = run_query(query_sessions)

if not sessions:
    st.success("🎉 Aucun client en attente. Tous les bots gèrent le trafic !")
else:
    st.info(f"⚡ Il y a {len(sessions)} client(s) qui attendent une réponse humaine.")
    
    # Création de colonnes : Liste à gauche, Zone de chat à droite
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("📱 Clients en attente")
        client_list = [f"{s[0]} (Assigné à l'agent: {s[1] or 'Aucun'})" for s in sessions]
        selected_client_str = st.radio("Sélectionnez un numéro à traiter :", client_list)
        selected_number = selected_client_str.split(" ")[0]

    with col2:
        st.subheader(f"💬 Discussion avec {selected_number}")
        
        # Bouton pour s'assigner le client
        if st.button("🙋‍♂️ Prendre la main sur ce client"):
            run_query(
                "UPDATE users_whatsappsession SET assigned_agent_id = %s WHERE whatsapp_number = %s",
                (agent_id, selected_number),
                is_select=False
            )
            st.success(f"Vous êtes maintenant responsable de {selected_number}")
            st.rerun()

        # Zone de saisie du message de négociation
        agent_message = st.text_area("Écrivez votre réponse commerciale ou de négociation :", placeholder="Ex: D'accord pour 15 000 CFA si vous prenez 2 sacs de céréales...")
        
        col_btn1, col_btn2 = st.columns(2)
        
        with col_btn1:
            if st.button("🚀 Envoyer le message sur WhatsApp"):
                if agent_message:
                    if send_whatsapp_message(selected_number, agent_message):
                        st.success("Message envoyé avec succès !")
                    else:
                        st.error("Erreur lors de l'envoi WhatsApp via Meta.")
                else:
                    st.warning("Le message est vide.")
                    
        with col_btn2:
            # Bouton crucial : repasser le client au bot pour libérer l'équipier
            if st.button("🤖 Relancer le Bot (Fin de discussion)"):
                run_query(
                    "UPDATE users_whatsappsession SET current_mode = 'BOT', assigned_agent_id = NULL WHERE whatsapp_number = %s",
                    (selected_number,),
                    is_select=False
                )
                # Envoyer un message de clôture poli
                send_whatsapp_message(selected_number, "Merci pour votre confiance ! L'assistant virtuel POLYRAAGA est de retour pour vos futures questions. 🤖")
                st.success("Client remis en mode automatique.")
                st.rerun()
