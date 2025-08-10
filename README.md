# Flask Sales Dashboard

![Flask](https://img.shields.io/badge/Flask-2.x-green)
![Chart.js](https://img.shields.io/badge/Chart.js-4.x-blue)

Dashboard web (HTML/Chart.js) qui **consomme l’API backend Flask** exposant les données chargées par l’ETL Airflow.  
Pipeline : `online_retail.csv → PostgreSQL → API Flask (backend) → Dashboard Flask (ce dépôt)`

## Fonctionnalités
- **Top 5 produits** (bar chart, CA estimé)
- **Répartition par pays** (pie chart)
- **Ventes journalières** (line chart)
- Filtre par période via `start` / `end` (`YYYY-MM-DD`)
- Aucune connexion directe à PostgreSQL : **tout passe par l’API** (`/products`, `/sales`)

## Prérequis
- Python 3.10+
- Backend accessible via `API_BASE_URL`

## Installation
    git clone <votre_repo>/flask_sales_dashboard.git
    cd flask_sales_dashboard
    pip install -r requirements.txt

## Configuration
Créer un fichier `.env` à la racine :
    
    API_BASE_URL=http://flask_sales_api:5000
    # Optionnel :
    # PORT=5001

## Lancement
    python run.py
    # puis ouvrir http://localhost:5001
