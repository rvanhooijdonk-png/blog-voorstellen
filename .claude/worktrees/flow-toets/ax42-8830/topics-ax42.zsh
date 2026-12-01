#!/bin/zsh
# topics-ax42.zsh (ax42-8830): AX42-laag voor de topic-generator. Wordt door installeer-ax42-8830.py geplaatst als
# /srv/studio/code/artikelstudio-ax42/topicgen/topics.zsh, naast een symlink topics.py -> /srv/studio/code/artikelstudio/topicgen/topics.py.
# De studio krijgt --topicgen /srv/studio/code/artikelstudio-ax42/topicgen en roept in wijze 'echt' deze topics.zsh aan; wijze 'nep'
# draait topics.py (de symlink) rechtstreeks en komt hier niet langs.
# Wat deze laag doet: de ongewijzigde topics.zsh uit de codelaag starten met de stemmen die de starter bij de start vaststelde
# (artikelstudio_ax42_start.py: codex2 OK -> opus,codex,gemini + broncontrole codex; anders opus,gemini + broncontrole gemini).
# topics.py neemt bij een herhaalde optie de laatste waarde, dus de toevoeging achteraan wint. Alleen voor 'alles' (de echte run);
# selecteer/controle/aanvul gaan ongewijzigd door.
ECHT=${ARTIKELSTUDIO_TOPICS_ZSH:-/srv/studio/code/artikelstudio/topicgen/topics.zsh}
ENGINES=${ARTIKELSTUDIO_ENGINES:-opus,gemini}
BRONCONTROLE=${ARTIKELSTUDIO_BRONCONTROLE:-gemini}
case $1 in
  selecteer|controle|aanvul) exec zsh $ECHT "$@" ;;
esac
exec zsh $ECHT "$@" --engines $ENGINES --broncontrole $BRONCONTROLE
