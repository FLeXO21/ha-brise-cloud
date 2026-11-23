# Van drie BRISE-entries naar één account-entry

## Belangrijk: eerst stabiliteit testen

Bij de update naar v0.9.0 blijven de bestaande drie Home Assistant-koppelingen bestaan, maar **delen ze één cloudlogin**. Je hoeft daarom **niets te verwijderen of opnieuw te configureren** om het inlogprobleem te testen.

Deze legacy-compatibiliteit bewaart per apparaat dezelfde `unique_id` en daarmee de bestaande aangepaste entiteitsnamen en dashboardverwijzingen. Als je huidige configuratie stabiel werkt, mag je de drie entries gerust laten staan.

## Optioneel: één account in de Home Assistant-UI

De nieuwe installatieflow is anders: je logt één keer in en alle gekoppelde C200-units worden automatisch onder één account-entry aangemaakt.

**Er is in v0.9.0 geen automatische conversie van drie bestaande entries naar één entry.** Dat vergt het verplaatsen van Home Assistant entity- en device-registryrecords en verdient een aparte, live-geteste migratie. Een geforceerde samenvoeging kan entity IDs, naamgeving, dashboardkaarten en automatiseringen verbreken.

Als je dit toch handmatig wilt doen:

1. Maak eerst een **volledige Home Assistant-back-up** (inclusief configuratie en `.storage`) en noteer de huidige `fan`- en sensorentiteits-ID's.
2. Controleer welke automatiseringen, scripts en dashboards deze IDs gebruiken.
3. Verwijder de drie oude BRISE-configuraties via Home Assistant.
4. Voeg **BRISE Cloud** opnieuw toe, maar nu slechts één keer met dezelfde accountgegevens.
5. Controleer de drie apparaten, stel zo nodig de entiteits-ID's opnieuw in en controleer je automatiseringen.

Dit is een **destructieve herconfiguratie**, geen naadloze migratie: behandel dit alleen als je bereid bent entiteitskoppelingen te herstellen. Verander **niet** rechtstreeks `.storage/core.config_entries` of de entity registry met een teksteditor.

## Kort advies

Voor de huidige installatie: **alleen upgraden en behouden wat al werkt**. Dan testen we de sessiedeling en opstartstabiliteit zonder risico voor je dashboards. Een geautomatiseerde, entiteits-ID-behoudende samenvoeging kan later als aparte migratiefunctie worden ontwikkeld en getest.
