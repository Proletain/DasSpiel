# ============================================================
# NPCs
# ============================================================
NPCS = {
    "village_innkeeper": {
        "id": "village_innkeeper", "name": "\u65c5\u5e97\u8001\u677f",
        "location_id": "village_breeze",
        "role": "innkeeper",
        "personality_tags": ["warm", "gossip"],
        "knowledge_tags": ["knows_local_fame"],
        "allowed_topics": ["greeting", "local_rumor", "rest_info"],
    },
    "village_guild_clerk": {
        "id": "village_guild_clerk", "name": "\u516c\u4f1a\u63a5\u5f85\u5458",
        "location_id": "village_breeze",
        "role": "guild_staff",
        "personality_tags": ["professional", "helpful"],
        "knowledge_tags": ["knows_local_fame", "hears_local_rumors"],
        "allowed_topics": ["greeting", "quest_info", "local_rumor"],
    },
    "border_innkeeper": {
        "id": "border_innkeeper", "name": "\u8fb9\u585e\u65c5\u5e97\u8001\u677f",
        "location_id": "border_town",
        "role": "innkeeper",
        "personality_tags": ["gruff", "honest"],
        "knowledge_tags": ["knows_local_fame"],
        "allowed_topics": ["greeting", "rest_info"],
    },
    "brothel_owner": {
        "id": "brothel_owner", "name": "\u98ce\u4fd7\u5e97\u5e97\u4e3b",
        "location_id": "border_town",
        "role": "brothel_staff",
        "personality_tags": ["discreet", "businesslike"],
        "knowledge_tags": ["knows_local_fame", "works_in_adult_industry"],
        "allowed_topics": ["greeting", "service_info"],
    },
    "lily": {
        "id": "lily", "name": "\u8389\u8389",
        "location_id": "any",
        "role": "companion",
        "personality_tags": ["caring", "loyal", "shy"],
        "knowledge_tags": ["companion_confidant"],
        "allowed_topics": ["greeting", "companion_talk", "quest_hint"],
    },
    "ruin_scholar": {
        "id": "ruin_scholar", "name": "\u9057\u8ff9\u5b66\u8005",
        "location_id": "village_breeze",
        "role": "scholar",
        "personality_tags": ["eccentric", "knowledgeable"],
        "knowledge_tags": ["hears_local_rumors"],
        "allowed_topics": ["greeting", "quest_hint", "local_rumor"],
    },

    # ---- Batch 10 vertical slice NPCs --------------------------------
    "village_elder": {
        "id": "village_elder", "name": "\u6751\u957f",
        "location_id": "village_breeze",
        "role": "quest_giver",
        "personality_tags": ["wise", "cautious"],
        "knowledge_tags": ["knows_local_fame", "hears_local_rumors"],
        "allowed_topics": ["greeting", "quest_info", "main_quest"],
    },
    "half_demon_stranger": {
        "id": "half_demon_stranger", "name": "\u9152\u7a96\u7684\u964c\u751f\u4eba",
        "location_id": "village_breeze",
        "role": "hidden_npc",
        "personality_tags": ["mysterious", "fearful", "grateful"],
        "knowledge_tags": ["knows_local_fame"],
        "allowed_topics": ["greeting", "half_demon_talk"],
    },
    "garrison_commander": {
        "id": "garrison_commander", "name": "\u683c\u5c14\u6d77\u59c6\u9a7b\u519b\u6307\u6325\u5b98",
        "location_id": "border_town",
        "role": "faction_representative",
        "personality_tags": ["authoritative", "calculating", "impatient"],
        "knowledge_tags": ["knows_local_fame", "hears_local_rumors"],
        "allowed_topics": ["greeting", "quest_info", "faction_quest"],
    },
}
