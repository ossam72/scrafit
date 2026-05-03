## 🔧 **Résoudre l'erreur : colonne latitude manquante**

### **Cause**
Les nouveaux champs de géolocalisation n'ont pas été ajoutés à la base de données.

### **Solution : Appliquer le script SQL**

**1. Ouvrez une nouvelle invite de commande** (Windows + R → `cmd` → Entrée)

**2. Naviguez vers le dossier du projet :**
```cmd
cd C:\Users\ASUS\Desktop\Scrafit
```

**3. Exécutez le script SQL :**
```cmd
psql -U scrafit_user -d scrafit_db -f migration_fix.sql
```

**4. Entrez le mot de passe** quand demandé : `scrafit_pass`

**5. Vérifiez que ça fonctionne :**
```cmd
python manage.py runserver
```

### **Contenu du script exécuté :**
- ✅ Ajout des colonnes `latitude`, `longitude`, `location_updated` à `users_user`
- ✅ Création de la table `catalogue_servicezone`
- ✅ Insertion d'une zone de service par défaut pour Ouagadougou
- ✅ Ajout d'une marque par défaut

### **Après application :**
- L'erreur disparaîtra
- La géolocalisation fonctionnera
- Les zones de service seront opérationnelles
- Le paiement intelligent sera actif

**Exécutez le script SQL maintenant et relancez le serveur !** 🚀