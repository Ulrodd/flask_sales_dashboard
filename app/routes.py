import os
import math
from datetime import date, timedelta, datetime
from collections import defaultdict

import requests
from dotenv import load_dotenv
from flask import Blueprint, current_app, render_template, request

load_dotenv()

ui_bp = Blueprint("ui", __name__)

def _api_base():
    # Flask config first, then env fallback
    return current_app.config.get("API_BASE_URL") or os.getenv("API_BASE_URL")

def _safe_get(path, params=None, timeout=15):
    url = f"{_api_base().rstrip('/')}{path}"
    try:
        r = requests.get(url, params=params or {}, timeout=timeout)
        r.raise_for_status()
        return r.json(), None
    except requests.RequestException as e:
        return None, f"{e.__class__.__name__}: {e}"

def _fetch_products_map():
    """
    Retourne {product_id: {"name": str, "price": float}}
    Essaie de paginer au besoin.
    """
    products = {}
    page = 1
    per_page = 200
    while True:
        data, err = _safe_get("/products", params={"page": page, "per_page": per_page})
        if err:
            break
        if not isinstance(data, list):
            break
        if not data:
            break
        for p in data:
            pid = p.get("id")
            if pid is not None:
                products[pid] = {
                    "name": p.get("name") or f"Product {pid}",
                    "price": float(p.get("price", 0.0)),
                }
        if len(data) < per_page:
            break
        page += 1
        if page > 10:  # garde-fou
            break
    return products

def _fetch_sales_pages(start=None, end=None, max_pages=10, per_page=200):
    """
    Récupère des ventes paginées depuis /sales.
    Retourne une liste d'objets vente (champ attendu: date, quantity, product_id, customer_id, éventuellement country).
    """
    all_rows = []
    for page in range(1, max_pages + 1):
        params = {"page": page, "per_page": per_page}
        if start:
            params["start"] = start
        if end:
            params["end"] = end
        payload, err = _safe_get("/sales", params=params)
        if err:
            break
        items = []
        if isinstance(payload, dict) and "items" in payload:
            items = payload.get("items", [])
        elif isinstance(payload, list):
            items = payload
        else:
            break
        all_rows.extend(items)
        if len(items) < per_page:
            break
    return all_rows

def _try_aggregated(path_params):
    """
    Tente une agrégation côté API si elle existe (ex: /sales?group_by=country).
    Retourne (data, error). data attendue sous forme [{"key": "...","value": number}, ...]
    """
    payload, err = _safe_get("/sales", params=path_params)
    if err:
        return None, err
    if isinstance(payload, dict) and "items" in payload and isinstance(payload["items"], list):
        # certains backends renvoient items=[{key, value}]
        return payload["items"], None
    if isinstance(payload, list) and payload and isinstance(payload[0], dict) and \
       ("key" in payload[0] and ("value" in payload[0] or "sum" in payload[0])):
        return payload, None
    # Sinon pas d’agrégat dispo
    return None, "No aggregated format"

def _parse_date(s, default=None):
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except Exception:
        return default

@ui_bp.route("/")
@ui_bp.route("/")
def dashboard():
    from datetime import date, timedelta, datetime
    today = date.today()
    default_start = today - timedelta(days=90)

    start = _parse_date(request.args.get("start"), default_start)
    end = _parse_date(request.args.get("end"), today)
    start_str, end_str = start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")

    errors = []
    top_label = "Chiffre d’affaires"
    pie_label = "CA par pays"
    daily_label = "CA quotidien"

    # --- fetch ---
    products_map = _fetch_products_map()
    sales_rows = _fetch_sales_pages(start=start_str, end=end_str)

    # --- agrégats CA & quantités ---
    from collections import defaultdict
    revenue_by_product, qty_by_product = defaultdict(float), defaultdict(int)
    revenue_by_country, qty_by_country = defaultdict(float), defaultdict(int)
    revenue_by_date, qty_by_date = defaultdict(float), defaultdict(int)

    for s in sales_rows:
        pid = s.get("product_id")
        qty = int(s.get("quantity") or 0)
        price = float(products_map.get(pid, {}).get("price", 0.0))
        country = s.get("country")
        # produit
        qty_by_product[pid] += qty
        revenue_by_product[pid] += qty * price
        # pays
        if country:
            qty_by_country[country] += qty
            revenue_by_country[country] += qty * price
        # date
        d = s.get("date")
        if d:
            try:
                dkey = datetime.fromisoformat(d).date().strftime("%Y-%m-%d")
            except Exception:
                dkey = str(d)[:10]
            qty_by_date[dkey] += qty
            revenue_by_date[dkey] += qty * price

    total_revenue = sum(revenue_by_product.values())

    # --- Top produits ---
    if total_revenue > 0:
        top5 = sorted(revenue_by_product.items(), key=lambda kv: kv[1], reverse=True)[:5]
        labels = [(products_map.get(pid, {}).get("name") or f"Product {pid}") for pid, _ in top5]
        values = [round(val, 2) for _, val in top5]
    else:
        top_label = "Quantités vendues"
        top5 = sorted(qty_by_product.items(), key=lambda kv: kv[1], reverse=True)[:5]
        labels = [(products_map.get(pid, {}).get("name") or f"Product {pid}") for pid, _ in top5]
        values = [int(val) for _, val in top5]
        errors.append("Prix produits à 0 → fallback en quantités.")
    top_products_data = {"labels": labels, "values": values}

    # --- Répartition par pays ---
    if total_revenue > 0 and revenue_by_country:
        labels = list(revenue_by_country.keys())
        values = [round(revenue_by_country[k], 2) for k in labels]
    else:
        if qty_by_country:
            pie_label = "Répartition (quantités)"
            labels = list(qty_by_country.keys())
            values = [int(qty_by_country[k]) for k in labels]
        else:
            labels, values = [], []
            errors.append("Pas de champ 'country' dans certaines ventes ou période vide.")
    sales_by_country = {"labels": labels, "values": values}

    # --- Ventes journalières ---
    if total_revenue > 0 and revenue_by_date:
        labels = sorted(revenue_by_date.keys())
        values = [round(revenue_by_date[k], 2) for k in labels]
    else:
        daily_label = "Quantités quotidiennes"
        labels = sorted(qty_by_date.keys())
        values = [int(qty_by_date[k]) for k in labels]
    daily_sales = {"labels": labels, "values": values}

    return render_template(
        "dashboard.html",
        start=start_str,
        end=end_str,
        top_products=top_products_data,
        sales_by_country=sales_by_country,
        daily_sales=daily_sales,
        top_label=top_label,
        pie_label=pie_label,
        daily_label=daily_label,
        errors=errors,
    )
