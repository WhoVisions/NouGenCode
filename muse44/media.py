"""Newscast rundown, article-audio queue, collection catalog, fuel calc, score trigger."""
def newscast_rundown(segments, good_news):
    """Segments in order, MUST end on good news."""
    assert good_news, "good-news closer required"
    return list(segments)+[{"kind":"good-news","title":good_news}]

def audio_queue(articles, wpm=160):
    return [{"title":a["title"],"minutes":round(a["words"]/wpm,1)} for a in articles]

def collection_checklist(catalog, owned):
    owned=set(owned)
    return {"owned":sorted(owned & set(catalog)),
            "missing":sorted(set(catalog)-owned),
            "complete_pct":round(100*len(owned & set(catalog))/len(catalog),1) if catalog else 0}

def fuel_fill(gauge_fraction, tank_gallons, price_per_gallon):
    gallons=round((1-gauge_fraction)*tank_gallons,2)
    return {"gallons":gallons,"cost":round(gallons*price_per_gallon,2)}

class ScoreTrigger:
    """Goal-light invariant: fire only on score increase, restore after."""
    def __init__(self): self.last=None
    def poll(self,score):
        fire = self.last is not None and score>self.last
        self.last=score; return fire

def shuffle_no_repeat(items, seed=0):
    """Pandora invariant: full shuffle before any repeat (deterministic)."""
    import random; out=list(items); random.Random(seed).shuffle(out); return out

def name_index(records):
    """Wendell invariant: every name in every record -> searchable index."""
    idx={}
    for rec in records:
        for name in rec.get("names",[]):
            idx.setdefault(name.lower(),[]).append(rec["id"])
    return idx
