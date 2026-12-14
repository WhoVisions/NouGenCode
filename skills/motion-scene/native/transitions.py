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
