# Publicatiepoort

PUBLICATIEREGEL (OB-2328/2329, Richard 05-12): niets wordt gepubliceerd zonder (1) GO van drie taalmodellen van verschillende aanbieders (Codex, Gemini, Claude), (2) een inline preview of concept voor Richard en (3) Richards expliciete ja per uiting en per kanaal. Eén ontbreekt: STOP.

Op deze site dwingt `bin/publicatiepoort.py` dat af:
- **CI:** `.github/workflows/pages.yml` deployt alleen als de poort doorlaat. De Pages-bron moet op "GitHub Actions" staan (build_type workflow), anders publiceert de oude branch-build alles zonder poort; die omschakeling gebeurt vóór de merge van de poort.
- **Lokaal:** `git config core.hooksPath .githooks`; de pre-push-hook draait dezelfde poort.

Per nieuwe of gewijzigde pagina (map op het hoogste niveau) hoort er een `GO.json` in die map. Het formaat staat bovenaan het script. De sha256 per bestand moet exact kloppen; een wijziging na de GO vraagt een nieuwe GO. Een pagina verwijderen mag altijd; (een deel van) de poort verwijderen vraagt een POORT-GO. GO-bestanden gaan niet online. Pagina's van vóór de poort worden alleen getoetst als ze opnieuw veranderen.
