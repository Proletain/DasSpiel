"""PH5-RECOVER-02 manual acceptance script."""
import sys, os
sys.path.insert(0, '.')
from DasSpiel.engine.game_state import GameState
from DasSpiel.engine.combat import CombatEvent

print('=== PH5-RECOVER-02 人工验收 ===\n')

# --- S1: Single enemy lethal ---
print('--- S1: 单敌人致死 ---')
gs = GameState()
gs.new_game('Test', 20, 'human')
gs.character.hp = 5
gs.character.money_copper = 3000
gs.start_combat(['giant_rat'])
cbt = gs.combat
cbt.player.hp = 1
cbt.character.hp = 1

for _ in range(len(cbt.turn_order) * 2):
    if cbt.is_enemy_turn():
        break
    cbt._next_turn()

assert cbt.is_enemy_turn()
cbt.enemy_turn()

assert cbt.combat_over
assert cbt.player.hp == 0
defeated = [e for e in cbt.events if e.event_type == 'player_defeated']
assert len(defeated) == 1
assert defeated[0].fatal == True
r = cbt.finish_combat()
assert r.victory == False
assert r.player_alive == False
applied = gs._apply_combat_result(r)
assert applied['defeated'] == True
assert applied['should_reload'] == True
print(f'  PASS: combat_over={cbt.combat_over}, player_hp={cbt.player.hp}')

# --- S2: Multi-enemy lethal ---
print('--- S2: 多敌人，其余停止 ---')
gs2 = GameState()
gs2.new_game('Test', 20, 'human')
gs2.start_combat(['goblin', 'goblin', 'forest_wolf'])
cbt2 = gs2.combat
cbt2.player.hp = 1
cbt2.character.hp = 1

for _ in range(len(cbt2.turn_order) * 2):
    if cbt2.is_enemy_turn():
        break
    cbt2._next_turn()

cbt2.enemy_turn()
assert cbt2.combat_over
defeated2 = [e for e in cbt2.events if e.event_type == 'player_defeated']
assert len(defeated2) == 1
print(f'  PASS: combat_over={cbt2.combat_over}, events={len(defeated2)}')

# --- S3: No duplicate events/penalties ---
print('--- S3: 重复结算零影响 ---')
r3 = cbt2.finish_combat()
defeated3 = [e for e in cbt2.events if e.event_type == 'player_defeated']
assert len(defeated3) == 1
r4 = cbt2.finish_combat()
assert r4.money_gained == 0
print(f'  PASS: events={len(defeated3)}, r3_money={r3.money_gained}, r4_money={r4.money_gained}')

# --- S4: Flee counterattack lethal ---
print('--- S4: 逃跑反击致死 ---')
gs4 = GameState()
gs4.new_game('Test', 20, 'human')
gs4.start_combat(['goblin'])
cbt4 = gs4.combat
cbt4.player.hp = 1
cbt4.character.hp = 1
cbt4.character.energy = 10

orig = cbt4.rng.roll_d20
cbt4.rng.roll_d20 = lambda: 1
try:
    evt = cbt4.player_action('flee')
    assert cbt4.combat_over
    defeated4 = [e for e in cbt4.events if e.event_type == 'player_defeated']
    assert len(defeated4) == 1
finally:
    cbt4.rng.roll_d20 = orig
print(f'  PASS: combat_over={cbt4.combat_over}, events={len(defeated4)}')

print('\n=== 人工验收全部通过 ===')
