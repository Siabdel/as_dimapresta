#!/usr/bin/env bash
# Smoke test complet de as_dimapresta — inspiré de l'outillage de test d'as_shoppy_frm_v2
# (.claude/skills/run-as-shoppy-frm/smoke.sh) : un script bash rejouable qui vérifie les
# endpoints clés via curl, plutôt que des vérifications manuelles au fil du développement.
# Ne remplace pas `manage.py test copro` (35 tests Django, unitaires) — le complète en
# testant le système déployé de bout en bout par de vraies requêtes HTTP, contre
# n'importe quel environnement (dev, Docker) via BASE=.
#
# Prérequis sur la base ciblée : `python manage.py seed_pilot && loaddata prestataires
# && seed_demo_data` déjà joués (sinon les comptes de démo n'existent pas — voir
# SCENARIO_DEMO.md).
#
# Usage :
#   ./smoke.sh                              # dev : http://localhost:8000
#   BASE=http://localhost:8090 ./smoke.sh   # Docker (derrière nginx)

set -uo pipefail

BASE="${BASE:-http://localhost:8000}"
PASS=0
FAIL=0

pass() { PASS=$((PASS + 1)); echo "  OK   $1"; }
fail() { FAIL=$((FAIL + 1)); echo "  FAIL $1"; }

json_get() { python3 -c "import sys, json; print(json.load(sys.stdin)$1)" 2>/dev/null; }
json_len() { python3 -c "import sys, json; print(len(json.load(sys.stdin)))" 2>/dev/null; }

token() {
  curl -s -X POST "$BASE/api/token/" -H "Content-Type: application/json" \
    -d "{\"username\": \"$1\", \"password\": \"$2\"}" | json_get "['access']"
}

status_code() { curl -s -o /dev/null -w "%{http_code}" "$@"; }

echo "== as_dimapresta smoke test — cible : $BASE =="

# 1. Le serveur répond (401 = vivant, juste pas authentifié)
code=$(status_code "$BASE/api/")
if [ "$code" = "401" ]; then pass "backend accessible ($BASE/api/ -> 401 attendu)"
else fail "backend inaccessible ou inattendu ($BASE/api/ -> $code, attendu 401)"; fi

# 2. Login des 4 comptes de démo (voir copro/management/commands/seed_demo_data.py)
ACCESS_GEST=$(token gestionnaire_pilote Demo-2026-gest)
ACCESS_CS=$(token cs_pilote Demo-2026-cs)
ACCESS_SYNDIC=$(token syndic_pilote Demo-2026-syndic)
ACCESS_DMR=$(token dmr_pilote Demo-2026-dmr)

for pair in "Gestionnaire:$ACCESS_GEST" "CS:$ACCESS_CS" "Syndic:$ACCESS_SYNDIC" "Prestataire DMR:$ACCESS_DMR"; do
  role="${pair%%:*}"; tok="${pair#*:}"
  if [ -n "$tok" ] && [ "$tok" != "None" ]; then pass "login $role"
  else fail "login $role — seed_pilot/loaddata prestataires/seed_demo_data ont-ils été joués sur cette base ?"; fi
done

# 3. /api/me/ cohérent pour un rôle interne
if [ -n "${ACCESS_GEST:-}" ] && [ "$ACCESS_GEST" != "None" ]; then
  roles=$(curl -s "$BASE/api/me/" -H "Authorization: Bearer $ACCESS_GEST" | json_get "['roles']")
  if [ "$roles" = "['Gestionnaire']" ]; then pass "/api/me/ roles = Gestionnaire"
  else fail "/api/me/ roles inattendus pour Gestionnaire : $roles"; fi
fi

# 4. Cloisonnement par prestataire (le point le plus important de l'app, voir
# SCENARIO_DEMO.md §4) : Gestionnaire/Syndic voient 2 incidents, DMR n'en voit qu'1.
if [ -n "${ACCESS_GEST:-}" ] && [ "$ACCESS_GEST" != "None" ] && [ -n "${ACCESS_DMR:-}" ] && [ "$ACCESS_DMR" != "None" ]; then
  n_gest=$(curl -s "$BASE/api/incidents/" -H "Authorization: Bearer $ACCESS_GEST" | json_len)
  n_dmr=$(curl -s "$BASE/api/incidents/" -H "Authorization: Bearer $ACCESS_DMR" | json_len)
  if [ "$n_gest" = "2" ]; then pass "Gestionnaire voit 2 incidents"
  else fail "Gestionnaire voit $n_gest incident(s) (attendu 2)"; fi
  if [ "$n_dmr" = "1" ]; then pass "DMR voit 1 incident (cloisonné par prestataire)"
  else fail "DMR voit $n_dmr incident(s) (attendu 1)"; fi
fi

# 5. Un Prestataire ne peut pas modifier un incident, même le sien
if [ -n "${ACCESS_DMR:-}" ] && [ "$ACCESS_DMR" != "None" ]; then
  inc_id=$(curl -s "$BASE/api/incidents/" -H "Authorization: Bearer $ACCESS_DMR" | json_get "[0]['id']")
  code=$(status_code -X PATCH "$BASE/api/incidents/$inc_id/" \
    -H "Authorization: Bearer $ACCESS_DMR" -H "Content-Type: application/json" \
    -d '{"titre": "tentative de modification par le smoke test"}')
  if [ "$code" = "403" ]; then pass "PATCH incident par DMR -> 403"
  else fail "PATCH incident par DMR -> $code (attendu 403)"; fi
fi

# 6. CS ne peut pas PATCH générique une Action, mais peut la valider via /valider/
# (faille d'élévation de privilège corrigée le 2026-07-22 — voir RAPPORT_ANALYSE_CRITIQUE_V2.md #1)
if [ -n "${ACCESS_CS:-}" ] && [ "$ACCESS_CS" != "None" ]; then
  action_id=$(curl -s "$BASE/api/actions/" -H "Authorization: Bearer $ACCESS_CS" | json_get "[0]['id']")
  code=$(status_code -X PATCH "$BASE/api/actions/$action_id/" \
    -H "Authorization: Bearer $ACCESS_CS" -H "Content-Type: application/json" \
    -d '{"description": "tentative de modification par le smoke test"}')
  if [ "$code" = "403" ]; then pass "PATCH générique action par CS -> 403"
  else fail "PATCH générique action par CS -> $code (attendu 403)"; fi

  code=$(status_code -X PATCH "$BASE/api/actions/$action_id/valider/" \
    -H "Authorization: Bearer $ACCESS_CS" -H "Content-Type: application/json" \
    -d '{"validation_CS": true}')
  if [ "$code" = "200" ]; then pass "PATCH /valider/ par CS -> 200"
  else fail "PATCH /valider/ par CS -> $code (attendu 200)"; fi

  # Remet l'état à Non — sans ça, une exécution laisserait l'action validée et
  # fausserait aussi bien une prochaine exécution de ce script que SCENARIO_DEMO.md §6.
  curl -s -X PATCH "$BASE/api/actions/$action_id/valider/" \
    -H "Authorization: Bearer $ACCESS_CS" -H "Content-Type: application/json" \
    -d '{"validation_CS": false}' > /dev/null
fi

echo "== $PASS OK / $FAIL FAIL =="
[ "$FAIL" -eq 0 ]
