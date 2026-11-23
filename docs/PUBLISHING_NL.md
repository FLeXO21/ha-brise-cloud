# BRISE Cloud v0.10.2 publiceren voor HACS / Home Assistant Marketplace

## 1. Een openbare GitHub-repository maken

Maak onder je eigen GitHub-account een **Public** repository met de naam `ha-brise-cloud`.
Schakel **Add a README file** in, zodat de standaardbranch `main` al bestaat. Laat Issues ingeschakeld.
Het resultaat is `https://github.com/FLeXO21/ha-brise-cloud` (pas de eigenaar aan als je een ander account gebruikt).

De bestaande gekoppelde GitHub-tools kunnen vervolgens bestanden aan die bestaande repository toevoegen, maar kunnen **geen nieuwe repository aanmaken**.

## 2. Bestanden publiceren

Optie A: geef door dat de repository bestaat; de projectbestanden kunnen dan via de gekoppelde GitHub-integratie worden geüpload.

Optie B, zelfstandig met Git op Linux:

```bash
git clone https://github.com/FLeXO21/ha-brise-cloud.git
cd ha-brise-cloud
# Pak de inhoud van de repository-ZIP hier uit, zodat hacs.json in de hoofdmap staat.
git add .
git commit -m "Publish BRISE Cloud 0.10.2"
git push origin main
```

Controleer dat de GitHub-workflows **HACS validation**, **hassfest** en **Offline protocol tests** slagen. De lokale tests hebben geen live BRISE-cloud gebruikt.

## 3. GitHub Release

Ga naar GitHub > Releases > Draft a new release en publiceer een **volledige release** (niet alleen een tag) met:

- Tag: `0.10.2`
- Release name: `BRISE Cloud v0.10.2`
- Target: `main`
- Mark as latest release (niet als prerelease)

Het versienummer is gelijk aan `custom_components/brise_cloud/manifest.json`.

## 4. In Home Assistant toevoegen

Op Home Assistant 2026.11 of later: **Settings > Marketplace > Add from link**, voeg `FLeXO21/ha-brise-cloud` toe en installeer de integratie. Op eerdere versies: HACS > Custom repositories > Integration.

De bestaande apparaten en configuratie-entries hoef je **niet te verwijderen**. Maak voor het overstappen van handmatig naar Marketplace voor de zekerheid een Home Assistant-back-up. Bij een herinstallatie van de bestanden met hetzelfde domein `brise_cloud` blijven de config entries behouden, zolang je de integratie-instellingen niet verwijdert.

## 5. Zichtbaar worden in de algemene catalogus

Een custom repository is direct via link beschikbaar. Voor opname in de algemene HACS/Marketplace-catalogus moet je repository voldoen aan de publicatieregels, groene HACS- en hassfest-checks hebben, en via een pull request aan `hacs/default` worden toegevoegd. De beoordeling gebeurt door de beheerders en kan maanden duren.

- https://contributors.home-assistant.io/marketplace/guides/catalog/
- https://www.home-assistant.io/integrations/marketplace/

## Veiligheid

Publiceer geen echte PCAPNG-bestanden, wachtwoorden, sessietokens, `.storage/core.config_entries` of persoonlijke apparaatgegevens. De repository is een onofficiële integratie en gebruikt een niet-gedocumenteerde cloud-API.
