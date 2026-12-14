"""Transition routing by scene pair. Priority: exact > Any->to >
from->Any > default. Dead entries reported as data."""
ANY = "Any"

class TransitionTable:
    def __init__(self, default=("fade", 300)):
        self.default = default; self.rows = {}

    def set(self, from_scene, to_scene, transition, ms):
        self.rows[(from_scene, to_scene)] = (transition, ms)

    def resolve(self, from_scene, to_scene):
        for key in ((from_scene, to_scene), (ANY, to_scene),
                    (from_scene, ANY), (ANY, ANY)):
            if key in self.rows: return self.rows[key]
        return self.default

    def audit(self, known_scenes, known_transitions):
        dead = []
        for (f, t), (tr, ms) in sorted(self.rows.items()):
            if f != ANY and f not in known_scenes:
                dead.append({"from": f, "to": t, "problem": "unknown from-scene"})
            if t != ANY and t not in known_scenes:
                dead.append({"from": f, "to": t, "problem": "unknown to-scene"})
            if tr not in known_transitions:
                dead.append({"from": f, "to": t, "problem": f"unknown transition {tr!r}"})
        return dead

    # --- Matrix surface (Transition Matrix invariant) ---
    def matrix(self, scenes):
        """Full scene x scene grid: {(from,to): (transition,ms) or None}.
        None = unset pair (falls through to Any/default at resolve time)."""
        return {(f, t): self.rows.get((f, t))
                for f in scenes for t in scenes if f != t}

    def completeness(self, scenes):
        m = self.matrix(scenes)
        unset = sorted(k for k, v in m.items() if v is None)
        return {"pairs": len(m), "set": len(m) - len(unset), "unset": unset}

    def fill_row(self, from_scene, scenes, transition, ms):
        for t in scenes:
            if t != from_scene: self.set(from_scene, t, transition, ms)
    def fill_column(self, to_scene, scenes, transition, ms):
        for f in scenes:
            if f != to_scene: self.set(f, to_scene, transition, ms)
    def fill_all(self, scenes, transition, ms, overwrite=False):
        for f in scenes:
            for t in scenes:
                if f != t and (overwrite or (f, t) not in self.rows):
                    self.set(f, t, transition, ms)
