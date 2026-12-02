#!/bin/zsh
# Topic-generator prototype (Richard OW-126138/9, proef C14): "Ik wil schrijven over X" -> onderwerpvoorstellen met scores en bronnen,
# daarna (verbeter1, Astra r2) een selectie van 6-10 per onderwerp: kop tegen bron, bronkracht, marktvraag, redactionele poort, ontdubbelen.
# gebruik: topics.zsh "<X>" [--doelgroep "..."] [--doel "..."] [--uit <map>] [--engines opus,codex,gemini] [--over <andere runmappen>]
#          [--broncontrole codex|gemini|droog|uit] [overige opties van topics.py]
#          topics.zsh selecteer --runs <map1>,<map2>,...   (alleen de nabewerking op bestaande ruwe uitvoer; geen zoekruns)
#          topics.zsh controle --runs <map1>,... [--broncontrole codex|gemini|droog]   (alleen de broncontrole van de koppen)
#          topics.zsh aanvul --runs <map1>,<map2>,... [--aanvullen N] [--aanvul-droog]   (verbeter2: tekort aanvullen met nieuwe ideeën)
# verbeter2 (Astra r3): 'alles' selecteert standaard samen met de andere runs in dezelfde map (SAMEN-selectie.md; --alleen = niet);
#          harde eisen bronpoort, NL-doelgroepvraag, dilemma, artikel én lezing; rangschikking op redactionele kracht; max 10.
# aannemelijk (OW-126839): --doelgroepvraag aannemelijk|gemeten (standaard aannemelijk). Zonder gemeten signaal (url + citaat of eigen
#          zoekdata) telt een redactionele inschatting met label 'niet gemeten'; de bronpoort, het dilemma en artikel+lezing blijven hard.
#          Vanaf 07-12 (SEO-weekcijfers): --doelgroepvraag gemeten.
# Zonder --doelgroep/--doel stelt het script één verduidelijkingsvraag (interactief) of stopt met exit 3 en print de vraag.
# Engines zoals ~/toezicht-gereedschap/onderzoek-invalshoek.sh: Opus (claude -p, websearch), Codex (--search), Gemini (API, Google Search).
H=${0:A:h}
X=$1; shift 2>/dev/null
[ -z "$X" ] && { print -u2 'gebruik: topics.zsh "<onderwerp>" [--doelgroep ...] [--doel ...] [--uit <map>] | topics.zsh selecteer|controle|aanvul --runs <mappen>'; exit 2; }
# relatieve-uit (WEBSITE 01-12): de engines en de broncontrole draaien met cwd=<run>/ruw; een relatief --uit/--runs/--over wijst
# daar naar niets (codex: 'No such file or directory (os error 2)', gemini: FileNotFoundError op vraag.md). Maak ze absoluut vóór er iets start.
# fix1 (codex3 NO_GO): alleen relatieve paden worden absoluut, t.o.v. de logische $PWD en lexicaal genormaliseerd (:a, geen
# symlinkresolutie; een kaal ${p:a} neemt de fysieke werkmap); absolute paden blijven byte-gelijk.
# --uit is één map (een komma hoort bij de naam); alleen --runs en --over zijn kommalijsten.
abs_pad() { if [[ -z $1 || $1 = /* ]]; then print -r -- "$1"; else print -r -- "${${:-$PWD/$1}:a}"; fi; }
abs_lijst() { local p; local -a r; for p in ${(s:,:)1}; do r+=("$(abs_pad "$p")"); done; print -r -- ${(j:,:)r}; }
A=()
while (( $# )); do
  case $1 in
    --uit) if (( $# > 1 )); then A+=($1 "$(abs_pad "$2")"); shift 2; else A+=($1); shift; fi ;;
    --uit=*) A+=("--uit=$(abs_pad "${1#*=}")"); shift ;;
    --runs|--over) if (( $# > 1 )); then A+=($1 "$(abs_lijst "$2")"); shift 2; else A+=($1); shift; fi ;;
    --runs=*|--over=*) A+=("${1%%=*}=$(abs_lijst "${1#*=}")"); shift ;;
    *) A+=("$1"); shift ;;
  esac
done
set -- "${A[@]}"
if [ "$X" = "selecteer" ] || [ "$X" = "controle" ] || [ "$X" = "aanvul" ]; then
  python3 $H/topics.py $X "$@"
  exit $?
fi
UIT=""; for ((i=1; i<=$#; i++)); do [ "${@[i]}" = "--uit" ] && UIT=${@[i+1]}; [[ ${@[i]} = --uit=* ]] && UIT=${@[i]#--uit=}; done
if [ -z "$UIT" ]; then UIT=$H/runs/$(print -r -- "$X" | tr 'A-Z ' 'a-z-' | tr -cd 'a-z0-9-'); set -- "$@" --uit "$UIT"; fi
T0=$(date +%s)
python3 $H/topics.py alles "$X" "$@" --engines "${ARTIKELSTUDIO_ENGINES:-opus,gemini}" --broncontrole "${ARTIKELSTUDIO_BRONCONTROLE:-gemini}"
E=$?
print "duur $(( $(date +%s) - T0 )) s, exit $E, uitvoer $UIT" >&2
exit $E
