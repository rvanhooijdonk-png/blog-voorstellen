#!/bin/zsh
# oud-terugval-8812.zsh (proef p1-3b, referentie): draait de terugval ZOALS GETOETST in r2, d.w.z. het zsh-blok onder '## 3. Terugval' uit
# oud-LEES-MIJ.md (kopie van LEES-MIJ.md sha256 41287a32..., de stand uit toets-launchagent-8812-r2), in de fixture van de proef.
# Alleen deze tekstvervangingen, zodat er geen launchctl draait en 8812 en ~/ niet geraakt worden (de rest is letterlijk):
#   launchctl -> $LAUNCHCTL (nep)   $HOME/toezicht-gereedschap en /Users/richardvanhooijdonk/toezicht-gereedschap -> $TG
#   $HOME/Library/LaunchAgents -> $LA   -iTCP:8812 en 'werkplek_server.py 8812' -> proefpoort
#   werkmap stack-director-recovery-048d59df -> $WERKMAP   venv-python -> $PY
# Het blok roept $TG/bin/controle-8812.zsh aan; de proef zet daar de oude controle (oud-controle-8812.zsh) neer.
# Omgeving: LAUNCHCTL TG LA PY WERKMAP POORT (en CONTROLE_LAUNCHCTL/CONTROLE_POORT voor de controle).
set -u
L=${0:A:h}/oud-LEES-MIJ.md
blok=$(awk '/^## 3\. Terugval/{s=1} s&&/^```zsh/{b=1; next} b&&/^```/{exit} b{print}' $L)
blok=${blok//\/Users\/richardvanhooijdonk\/Developer\/stack-director-recovery-048d59df/\$WERKMAP}
blok=${blok//\/Users\/richardvanhooijdonk\/Developer\/trend-pipeline\/venv\/bin\/python/\$PY}
blok=${blok//\/Users\/richardvanhooijdonk\/toezicht-gereedschap/\$TG}
blok=${blok//\$HOME\/toezicht-gereedschap/\$TG}
blok=${blok//\$HOME\/Library\/LaunchAgents/\$LA}
blok=${blok//-iTCP:8812/-iTCP:\$POORT}
blok=${blok//werkplek_server.py 8812/werkplek_server.py \$POORT}
blok=${blok//launchctl /\$LAUNCHCTL }
print -r -- "--- oud blok (na vervanging) ---"; print -r -- "$blok"; print -r -- "--- einde blok ---"
eval "$blok"
