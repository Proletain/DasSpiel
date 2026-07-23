"""Quest management system with event-driven objective tracking."""
from __future__ import annotations
from typing import Optional
from ..data.game_data import QUESTS


class QuestState:
    """Tracks state of a single quest."""

    def __init__(self, quest_id: str):
        self.id = quest_id
        self.state: str = "locked"
        self.objectives: list[dict] = []
        self._init_objectives()

    def _init_objectives(self):
        q = QUESTS.get(self.id, {})
        for obj in q.get("objectives", []):
            self.objectives.append({
                "type": obj["type"],
                "target": obj["target"],
                "required": obj.get("count", 1),
                "location": obj.get("location"),
                "current": 0,
                "met": False,
            })

    @property
    def all_objectives_met(self) -> bool:
        return all(o["met"] for o in self.objectives)

    def handle_kill(self, enemy_id: str):
        for obj in self.objectives:
            if obj["type"] == "kill" and obj["target"] == enemy_id:
                obj["current"] += 1
                if obj["current"] >= obj["required"]:
                    obj["met"] = True

    def handle_collect(self, item_id: str, has_count: int):
        for obj in self.objectives:
            if obj["type"] == "collect" and obj["target"] == item_id:
                obj["current"] = min(has_count, obj["required"])
                obj["met"] = (has_count >= obj["required"])

    def handle_visit(self, location_id: str):
        for obj in self.objectives:
            if obj["type"] == "visit" and obj["target"] == location_id:
                obj["met"] = True

    def handle_find(self, item_id: str, location_id: str):
        for obj in self.objectives:
            if obj["type"] == "find" and obj["target"] == item_id:
                obj_loc = obj.get("location", "")
                if not obj_loc or obj_loc == location_id:
                    obj["met"] = True

    def handle_defeat_boss(self, enemy_id: str):
        for obj in self.objectives:
            if obj["type"] == "defeat_boss" and obj["target"] == enemy_id:
                obj["met"] = True

    def check_collect_met(self, item_id: str, has_count: int):
        self.handle_collect(item_id, has_count)

    def active_objectives_summary(self) -> list[str]:
        lines = []
        for obj in self.objectives:
            mark = "\u2713" if obj["met"] else "\u25cb"
            lines.append(f"  {mark} {self._describe_objective(obj)} ({obj['current']}/{obj['required']})")
        return lines

    def _describe_objective(self, obj: dict) -> str:
        from ..data.game_data import ENEMIES, ITEMS, LOCATIONS
        t = obj["type"]
        target = obj["target"]
        if t == "kill":
            enemy = ENEMIES.get(target, {})
            return f"击败 {enemy.get('name', target)} \u00d7{obj.get('required', 1)}"
        elif t == "collect":
            item = ITEMS.get(target, {})
            return f"收集 {item.get('name', target)} \u00d7{obj.get('required', 1)}"
        elif t == "visit":
            loc = LOCATIONS.get(target, {})
            return f"前往 {loc.get('name', target)}"
        elif t == "find":
            item = ITEMS.get(target, {})
            loc_name = LOCATIONS.get(obj.get("location", ""), {}).get("name", obj.get("location", "?"))
            return f"\u5728{loc_name}\u627e\u5230 {item.get('name', target)}"
        elif t == "defeat_boss":
            enemy = ENEMIES.get(target, {})
            return f"击败 {enemy.get('name', target)}"
        return target

    def to_dict(self) -> dict:
        return { "id": self.id, "state": self.state,
                 "objectives": [o.copy() for o in self.objectives] }

    @classmethod
    def from_dict(cls, d: dict) -> "QuestState":
        qs = cls(d["id"])
        qs.state = d["state"]
        qs.objectives = d.get("objectives", [])
        return qs


class QuestManager:
    """Manages all quests with event-driven objective tracking."""

    def __init__(self):
        self.quests: dict[str, QuestState] = {}
        for qid in QUESTS:
            self.quests[qid] = QuestState(qid)

    def initialize(self):
        for qid, qs in self.quests.items():
            if qs.state == "locked":
                quest_def = QUESTS[qid]
                if not quest_def.get("prerequisites"):
                    qs.state = "available"

    def on_quest_completed(self, quest_id: str):
        for qid, qs in self.quests.items():
            if qs.state == "locked":
                quest_def = QUESTS[qid]
                prereqs = quest_def.get("prerequisites", [])
                if quest_id in prereqs:
                    all_met = all(
                        self.quests[p].state == "completed"
                        for p in prereqs
                    )
                    if all_met:
                        qs.state = "available"

    def handle_event(self, event_type: str, event_data: dict):
        """Route game events to active quest objectives. Only update active quests."""
        newly_met = []
        for qs in self.quests.values():
            if qs.state != "active":
                continue
            if event_type == "enemy_defeated":
                qs.handle_kill(event_data.get("enemy_id", ""))
            elif event_type == "item_found":
                qs.handle_find(event_data.get("item_id", ""),
                               event_data.get("location_id", ""))
            elif event_type == "location_changed":
                qs.handle_visit(event_data.get("location_id", ""))
            elif event_type == "inventory_changed":
                item_id = event_data.get("item_id", "")
                count = event_data.get("count", 0)
                qs.handle_collect(item_id, count)
            elif event_type == "boss_defeated":
                qs.handle_defeat_boss(event_data.get("enemy_id", ""))

            if qs.all_objectives_met and qs.state == "active":
                qs.state = "objectives_met"
                newly_met.append(qs.id)
        return newly_met

    def accept(self, quest_id: str, level: int) -> str:
        if quest_id not in self.quests:
            return "\u672a\u77e5\u4efb\u52a1"
        qs = self.quests[quest_id]
        if qs.state != "available":
            return f"\u4efb\u52a1\u72b6\u6001\u4e0d\u662f\u53ef\u63a5\u53d6\uff08\u5f53\u524d\uff1a{qs.state}\uff09"

        quest_def = QUESTS[quest_id]
        if "requires_level" in quest_def and level < quest_def["requires_level"]:
            return f"\u9700\u8981\u7b49\u7ea7 {quest_def['requires_level']}"

        qs.state = "active"
        return ""

    def abandon(self, quest_id: str) -> str:
        if quest_id not in self.quests:
            return "\u672a\u77e5\u4efb\u52a1"
        qs = self.quests[quest_id]
        if qs.state != "active":
            return "\u53ea\u80fd\u653e\u5f03\u8fdb\u884c\u4e2d\u7684\u4efb\u52a1"

        quest_def = QUESTS[quest_id]
        if quest_def.get("is_main"):
            return "\u4e3b\u7ebf\u4efb\u52a1\u4e0d\u80fd\u653e\u5f03"

        qs.state = "available"
        # Reset objectives
        qs._init_objectives()
        return ""

    def update_objectives(self, character) -> list[str]:
        """Re-evaluate collect objectives. Returns newly-completed quest IDs."""
        completed = []
        for qs in self.quests.values():
            if qs.state != "active":
                continue
            for obj in qs.objectives:
                if obj["type"] == "collect":
                    qs.check_collect_met(obj["target"], character.count_item(obj["target"]))
            if qs.all_objectives_met and qs.state == "active":
                qs.state = "objectives_met"
                completed.append(qs.id)
        return completed

    def complete(self, quest_id: str, character, current_location: str = None) -> dict:
        if quest_id not in self.quests:
            return {"error": "\u672a\u77e5\u4efb\u52a1"}
        qs = self.quests[quest_id]
        if qs.state != "objectives_met":
            return {"error": "\u4efb\u52a1\u76ee\u6807\u672a\u5b8c\u6210"}

        quest_def = QUESTS[quest_id]
        quest_loc = quest_def.get("location", "")
        if current_location and quest_loc and current_location != quest_loc:
            loc_name = LOCATIONS.get(quest_loc, {}).get("name", quest_loc)
            return {"error": f"必须在 {loc_name} 交付此任务"}

        for obj in qs.objectives:
            if obj["type"] == "collect":
                character.remove_item(obj["target"], obj["required"])

        rewards = quest_def["rewards"]
        character.money_copper += rewards.get("money", 0)
        character.village_reputation = max(-100, min(100,
            character.village_reputation + rewards.get("reputation", 0)))
        exp = rewards.get("exp", 0)
        result = character.grant_exp(exp)
        qs.state = "completed"

        self.on_quest_completed(quest_id)

        return { "name": quest_def["name"], "money": rewards.get("money", 0),
                 "exp": exp, "reputation": rewards.get("reputation", 0),
                 "levels_gained": result["levels"],
                 "attr_points_gained": result["attr_points_gained"] }

    def get_available_quests(self, location_id: str, level: int) -> list[dict]:
        result = []
        for qid, qs in self.quests.items():
            if qs.state != "available":
                continue
            qd = QUESTS[qid]
            if qd.get("giver", ""):
                loc = qd.get("location", "")
                if loc != location_id and LOCATIONS.get(loc, {}).get("name") != location_id:
                    continue
            if "requires_level" in qd and level < qd["requires_level"]:
                continue
            result.append({"id": qid, "name": qd["name"], "description": qd.get("description", ""),
                           "rewards": qd.get("rewards", {})})
        return result

    def get_active_quests(self) -> list[dict]:
        result = []
        for qid, qs in self.quests.items():
            if qs.state in ("active", "objectives_met"):
                qd = QUESTS[qid]
                result.append({"id": qid, "name": qd["name"], "state": qs.state,
                               "objectives": qs.objectives})
        return result

    def to_dict(self) -> dict:
        return {"quests": {k: v.to_dict() for k, v in self.quests.items()}}

    @classmethod
    def from_dict(cls, d: dict) -> "QuestManager":
        qm = cls()
        for qid, qd in d.get("quests", {}).items():
            qm.quests[qid] = QuestState.from_dict(qd)
        return qm


# Local import
from ..data.game_data import LOCATIONS
