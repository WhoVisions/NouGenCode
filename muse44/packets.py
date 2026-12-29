"""Dispute packet, second-checker, domain migration, scam-email triage."""
import re
def dispute_packet(kind, account_ref, amount, dates, evidence):
    assert kind in ("collections","refund","charge")
    return {"kind":kind,"account_ref":account_ref,"amount":amount,"dates":list(dates),
            "evidence":list(evidence),
            "checklist":["verify amount+date against statement","attach evidence",
                         "written dispute, keep copy","calendar follow-up 30d",
                         "captain approves before sending"],
            "ready": bool(account_ref and amount and evidence)}

def second_check(expression, claimed):
    """Recompute arithmetic independently; flag mismatch (HOA-math invariant)."""
    if not re.fullmatch(r"[0-9+\-*/(). ]+", expression): raise ValueError("arithmetic only")
    actual=eval(expression, {"__builtins__":{}}, {})
    return {"actual":actual,"claimed":claimed,"match":abs(actual-claimed)<0.005,
            "delta":round(actual-claimed,4)}

def domain_migration_checklist(domain):
    return [f"export DNS zone for {domain}","lower TTL 24h before move",
            "unlock + auth code","recreate A/AAAA/CNAME/MX/TXT at new registrar",
            "verify MX/SPF/DKIM/DMARC","raise TTL after propagation","keep old registrar until verified"]

SCAM_SIGNALS=["gift card","wire transfer","urgent","verify your password","crypto","suspended"]
def scam_triage(text, sender_domain, expected_domain=None):
    hits=[s for s in SCAM_SIGNALS if s in text.lower()]
    mismatch = bool(expected_domain and sender_domain!=expected_domain)
    score=len(hits)+(2 if mismatch else 0)
    return {"signals":hits,"domain_mismatch":mismatch,"score":score,
            "verdict":"likely-scam" if score>=3 else "review" if score else "no-signals"}

def call_brief(business, service, questions):
    """Outbound-call invariant without any calling service: brief+readback."""
    return {"business":business,"service":service,"questions":list(questions),
            "readback":["price","earliest availability","conditions","name of person spoken to"]}
