## v0.10.2 – Opstartstatus en knoppen herstellen

- Herstelt een regressie in v0.10.1: de C200-fan kan na een Home Assistant-herstart de status `unknown` hebben omdat het apparaat de huidige modus niet betrouwbaar terugmeldt. De `fan`-entiteit start nu als **Uit (aangenomen)** en de kaart behandelt eventueel gecachte `unknown` ook als Uit. Een onbekende stand blokkeert niet langer de aan/uit- of modusknoppen.
- Alleen `unavailable` blokkeert bediening; dat is ook te herkennen aan een niet-toegestane cursor in plaats van een misleidende laadcursor.
- Een lopende serviceaanvraag toont een voortgangscursor. De stabiele DOM-elementen van v0.10.1 blijven behouden.
- Nieuwe regressietests dekken onbekende opstartstatus, selectie van een modus en een echt onbeschikbare fan af.
- De backend behoudt `assumed_state=True`; **Uit bij opstarten is geen fysieke terugmelding**. De C200 kan nog aan staan terwijl de kaart Uit toont. Na een succesvol Home Assistant-commando wordt de aanname bijgewerkt; niet na niet-geverifieerde cloudvelden.
- Frontendresource krijgt een nieuwe cacheversie (`?v=0.10.2`). Geen wijzigingen aan cloudlogin, tokenbeheer, polls of sensorparser.

## v0.10.1 – Stabiele dashboardbediening (frontendfix)

- Behoudt bestaande knop-elementen bij Home Assistant statusupdates in plaats van de volledige kaart telkens opnieuw op te bouwen. Hiermee verdwijnen klikdoelen niet tussen pointerdown en click.
- Alleen teksten, sensormetingen, ingeschakelde modus en buttonstatus worden bijgewerkt; bij wijziging van apparaten verandert alleen de benodigde DOM.
- Power en moduskeuze werken met dezelfde ongewijzigde Home Assistant `fan` services; gelijktijdige commando's naar één C200 worden geblokkeerd totdat een verzoek is afgerond.
- Cache-busting van de gebundelde JavaScript-resource naar `?v=0.10.1`.
- Geen wijzigingen aan login, cloudpolling, sensoren of apparaatsessie.

## v0.10.0 – Bundled C200 dashboard card

- Shipped `custom:brise-c200-card` directly within the existing BRISE Cloud integration; no `custom:button-card` dependency.
- Home Assistant automatically serves and loads the card JavaScript via the `frontend` / `http` integration dependencies.
- One YAML card without `entity` automatically displays all BRISE C200s; optionally specify a `fan` entity to show one unit.
- PM2.5, temperature, and humidity sensors are discovered by shared Home Assistant device ID and sensor class, not by editable entity names.
- Uses native `fan.turn_on` with `preset_mode` so choosing a mode powers on the unit even when off.
- Existing account session pooling, polling and C200 sensors/commands unchanged.
- Added Python and Node frontend smoke tests, including three distinct devices and renamed sensor entities.

# Changelog

## 0.9.0 – Shared account sessions and multi-device setup

- One `BriseClient` login/token and UUID shared across all Home Assistant entries of the same BRISE account and server.
- Serialize token acquisition and token refresh: concurrent expired sessions trigger only one relogin.
- New installs register one account entry with all discovered C200 devices.
- Existing v0.8.x per-device entries remain supported with their original device and entity identities.
- Startup retrieves the live inventory for account-level entries and merges it with cached devices instead of removing temporarily missing devices.
- Handle brief polling outages by marking cached values stale; fail and mark unavailable on a prolonged outage.
- Register `config_entry` with DataUpdateCoordinator to follow current Home Assistant setup/retry semantics.
- Add an explicit config entry v3 -> v4 migration, preserving old entry data.
- Add offline regression tests for concurrent logins, refreshes, device commands and recovery.

**No automatic 3-entry to 1-entry registry merge**: that requires opt-in migration with verified entity-ID retention.
