# vervallen-v1: niet meer gebruiken

Pakket ax42-8812 (01-12, 17:2x) gebruikte deze bestanden. Ze zijn vervangen in ax42-8812-498ed08d (01-12, 23:3x):

- `server/werkplek_server.py` en `server-ax42.diff` (Mac-server 640028772be3 met de credentialpatch): vervangen door de ongewijzigde server van stand 498ed08d plus `werkplek_ax42_start.py`. De server moet sha-gelijk blijven aan MANIFEST 498ed08d.
- `migratie-longread-nl.sh` en `migratie_hulp.py` (eigen tar-route, code en staat samen): vervangen door `indeling.py splits` en `indeling.py controleer`. De kopie loopt via de bestaande route van VERHUIS, in twee delen: code en data.
- `terugval-ax42-8812.sh` (staat naast de code): vervangen door `terugzet-ax42-8812.sh` op de AX42 en `indeling.py terug` op de Mac.

Ze staan hier alleen ter vergelijking. Ze vallen niet onder BRON-SHA256SUMS en het installatiescript gebruikt ze niet.
