# BRISE C200-dashboardkaart

De dashboardkaart wordt met BRISE Cloud meegeleverd en automatisch als frontend-module beschikbaar gemaakt.

## Alle apparaten automatisch

Plak één kaart in je Home Assistant-dashboard:

```yaml
type: custom:brise-c200-card
```

De kaart zoekt alle `BRISE Cloud`-ventilatoren en koppelt de sensoren via dezelfde Home Assistant-apparaat-ID. De namen van de sensoren of ventilatoren mag je aanpassen zonder de kaart te breken.

## Eén specifieke C200

```yaml
type: custom:brise-c200-card
entity: fan.brise_c200_aircleaner
```

De kaart bevat aan/uit, Auto, Eco, Turbo en BRISE. Naast PM2.5, temperatuur en luchtvochtigheid toont de kaart het VOC-niveau op de BRISE-schaal van 0 tot 3. Het kiezen van een modus schakelt een uitgeschakelde C200 meteen in.

## Installeren

1. Installeer BRISE Cloud via Marketplace/HACS, of kopieer `custom_components/brise_cloud` met alle bestanden en de nieuwe `frontend`-map.
2. Herstart Home Assistant.
3. Herlaad de browser met Ctrl+F5 om het nieuwe kaartscript in te laden.
4. Voeg de kaart toe via Dashboard bewerken > Kaart toevoegen > Handmatig.

Er is geen `custom:button-card` meer nodig voor de nieuwe kaart.

### Kan de kaart automatisch op de apparaatpagina verschijnen?

Nee. Home Assistant biedt geen stabiele ondersteunde methode waarmee de integratie de bestaande dashboards of standaard apparaatdetailpagina automatisch verandert. De kaart wordt automatisch *meegeleverd*, maar plaats je zelf eenmaal op het dashboard. Zonder `entity:` verschijnt iedere gekoppelde C200 automatisch in die ene kaart.

### Kaart wordt niet herkend

Controleer of `/config/custom_components/brise_cloud/frontend/brise-c200-card.js` bestaat. Als een hard refresh niet helpt, controleer de browserconsole en de Home Assistant-log. Als handmatige fallback kun je in **Instellingen > Dashboards > Resources** het module-URL `/brise_cloud/brise-c200-card.js?v=2` registreren. Voeg hem niet dubbel toe als hij al werkt.

### Naam en aan/uit-status

De kaart gebruikt de huidige Home Assistant-entiteitsnaam. De ventilatormodus is voorlopig een aangenomen toestand op basis van het laatst geaccepteerde Home Assistant-commando: veranderingen in de BRISE-app worden mogelijk niet meteen herkend. De sensoren zijn de door de integratie opgehaalde metingen.
