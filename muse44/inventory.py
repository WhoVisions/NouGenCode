"""Shelf-photo reorder + QR intake invariants. Pure logic, no I/O."""
from dataclasses import dataclass

@dataclass
class Item:
    name: str; on_hand: float; par: float; unit: str = "ea"
    vendor_prices: dict = None  # vendor -> price per unit

def reorder_list(items, buffer=0.0):
    """Items below par+buffer, cheapest vendor chosen, qty to reach par."""
    out=[]
    for it in items:
        need = it.par*(1+buffer) - it.on_hand
        if need <= 0: continue
        prices = it.vendor_prices or {}
        vendor = min(prices, key=prices.get) if prices else None
        out.append({"name":it.name,"qty":round(need,3),"unit":it.unit,
                    "vendor":vendor,"unit_price":prices.get(vendor) if vendor else None,
                    "line_cost":round(need*prices[vendor],2) if vendor else None})
    return sorted(out, key=lambda r:r["name"])

def order_total(rows):
    return round(sum(r["line_cost"] or 0 for r in rows),2)

QR_FIELDS = ["driver","company","truck","load_id","arrival_iso","phone"]
def validate_qr_intake(row):
    missing=[f for f in QR_FIELDS if not str(row.get(f,"")).strip()]
    return {"ok":not missing,"missing":missing,
            "normalized":{f:str(row.get(f,"")).strip() for f in QR_FIELDS}}

def listing_fixes(listings):
    """Gerald invariant: flag listings missing photo/size/color data."""
    out=[]
    for l in listings:
        issues=[k for k in ("photo","sizes","colors") if not l.get(k)]
        if issues: out.append({"id":l.get("id"),"issues":issues})
    return out
