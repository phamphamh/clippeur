#!/bin/zsh
# lance.sh <gerant|fabrique|publication> : lance un rendez-vous, sans fenêtre ouverte. Appelé par le Mac (auto/installe.sh).
# Tout arrêter : touch auto/STOP. Reprendre : rm auto/STOP.
cd "$(dirname "$0")/.." || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH" LANG="fr_FR.UTF-8"
ROLE="$1"
case "$ROLE" in
  gerant)      MODELE=opus ;;
  fabrique)    MODELE=opus ;;     # elle répartit ; elle donne les modèles légers aux monteurs et aux contrôleurs
  publication) MODELE=sonnet ;;
  *) echo "rôle inconnu : $ROLE"; exit 2 ;;
esac
mkdir -p auto/logs auto/verrous
dit() { echo "$(date '+%Y-%m-%d %H:%M') $ROLE : $1" >> auto/logs/passages.log; }
[ -f auto/STOP ] && { dit "arrêt demandé, rien lancé"; exit 0; }

# Un seul passage par rôle : le verrou tient tant que son processus vit.
V="auto/verrous/$ROLE"
if ! mkdir "$V" 2>/dev/null; then
  kill -0 "$(cat "$V/pid" 2>/dev/null)" 2>/dev/null && { dit "le passage précédent tourne encore"; exit 0; }
fi
echo $$ > "$V/pid"
trap 'rm -f "$V/pid"; rmdir "$V"' EXIT

# Le Mac sort de veille : on attend le réseau, 30 min au plus.
n=0
until curl -s -m 8 -o /dev/null https://api.anthropic.com; do
  n=$((n + 1)); [ $n -gt 60 ] && { dit "pas de réseau, rien lancé"; exit 0; }
  sleep 30
done

dit "début ($MODELE)"
caffeinate -i claude -p "Lis .claude/skills/clippeur/SKILL.md puis .claude/skills/clip-$ROLE/SKILL.md, et fais ce rendez-vous jusqu'au bout. Personne ne te répondra." \
  --model "$MODELE" --permission-mode auto > "auto/logs/$ROLE-$(date +%F-%H%M).txt" 2>&1
dit "fin (code $?)"
