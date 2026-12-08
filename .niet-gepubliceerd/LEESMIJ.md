# Niet gepubliceerd (08-12-2026, werkvoorraad 6182, op verzoek van TOEZICHT)

Deze pagina's hebben geen GO.json en zijn na de publicatiepoort (OB-2328/2329, 06-12) gewijzigd. Daardoor weigerde de poort sinds
06-12 elke Pages-deploy, ook voor pagina's die wel getoetst zijn (CI-run 48067321114). Ze zijn niet gewist, alleen uit de Pages-bouw
gehaald: een map met een punt ervoor publiceert de poort niet.

Een pagina komt terug online als de eigenaar hem met een eigen GO.json terugzet in de Pages-boom: drie keer GO (Codex, Gemini,
Claude), een preview en een ja van Richard per pagina.

| Pagina | Eigenaar | Wie schrijft hem |
|---|---|---|
| index.html (hoofdmap) | SEA | handmatig; het advies over de SEO-repo's was eenmalig en is afgehandeld. SEA stemde 08-12 in met het weghalen; moet de pagina terug, dan levert SEA zelf een GO.json |
| groeibord/ | SEO/GEO (blog-seo-geo) | job groeibord, dagelijks (cloud en Mac) |
| keuring/ | SEO/GEO (blog-seo-geo) | bin/keuring-stand.py, dagelijks na de nachtrun |
| legenda-trends-2027/ | PIPELINE of TRECHTER (niet bevestigd; MARKETING is het niet en stemt in met het weghalen) | voorstel bij OW-142861 |
| ochtend/ | SEO/GEO (blog-seo-geo) | job ochtendverslag, dagelijks |
| status/ | SEO/GEO (blog-seo-geo) | job status-uur, elke drie uur (cloud) |

De jobs van blog-seo-geo schrijven sinds werkvoorraad 6182 alleen nog in de Pages-boom als een GO.json de nieuwe inhoud exact dekt;
anders blijft hun pagina in hun eigen datamap.
