# Installasjon

Med HACS tar installasjonen rundt fem minutter. Integrasjonen settes opp i grensesnittet etterpå (se [Konfigurasjon](03-konfigurasjon.md)).

## Krav før installasjon

- Home Assistant 2024.12 eller nyere.
- HACS installert, eller tilgang til mappen `/config` med for eksempel tillegget Samba share.
- Alarmo (eller et annet alarmpanel) og sensorene er satt opp i Home Assistant.
- Opplysningene fra alarmsentralen er klare (se [Konfigurasjon](03-konfigurasjon.md)).

## Installasjon med HACS

1. Åpne **HACS** i Home Assistant.
2. Trykk på de tre prikkene øverst til høyre og velg **Egendefinerte repoer** (Custom repositories).
3. Lim inn `https://github.com/jansog/ha-sia-dc09`, velg typen **Integrasjon** og trykk **Legg til**.
4. Søk etter **SIA DC-09 Transmitter** i HACS, åpne den og trykk **Last ned**.
5. Gå til **Innstillinger → System**, trykk på av/på-knappen og velg **Start Home Assistant på nytt**.
6. Gå til **Innstillinger → Enheter og tjenester → Legg til integrasjon** og søk etter **SIA DC-09**.

## Manuell installasjon

1. Last ned koden fra GitHub (**Code → Download ZIP**) og pakk den ut.
2. Installer tillegget **Samba share** under **Innstillinger → Tillegg**, sett et passord og start det.
3. Åpne `\\homeassistant.local\config` på Windows, eller `smb://homeassistant.local/config` på Mac.
4. Kopier mappen `custom_components/sia_dc09` til `/config/custom_components/sia_dc09`. Ta med undermappen `translations`.
5. Start Home Assistant på nytt og legg til integrasjonen som i trinn 6 over.

Kjører Home Assistant i Docker (Container), finnes ikke menyen Tillegg. Kopier da mappen rett inn i config-volumet.

## Oppdatering

Nye versjoner vises som en oppdatering under **Innstillinger** og i HACS.

1. Les endringsloggen før du oppdaterer.
2. Trykk **Oppdater** i HACS og start Home Assistant på nytt.
3. Sjekk at **Forbindelse** står som tilkoblet, og send en testrapport.

Hendelser i køen og innstillingene beholdes ved oppdatering. Avtal gjerne med sentralen når du oppdaterer, siden forbindelsen er nede under omstarten.

## Flytte fra YAML-oppsett

Tidlige versjoner ble satt opp med en `sia_dc09:`-blokk i `configuration.yaml`. Ved første omstart med versjon 1.1 eller nyere hentes blokken inn som en integrasjon i grensesnittet.

1. Start Home Assistant på nytt og sjekk at integrasjonen vises under **Enheter og tjenester**.
2. Fjern `sia_dc09:`-blokken fra `configuration.yaml`.
3. Gjør senere endringer under **Konfigurer**.

## Avinstallering

Gi beskjed til alarmsentralen først. Ellers får de alarm om at linjetesten har stoppet.

1. Gå til **Innstillinger → Enheter og tjenester → SIA DC-09**, trykk på de tre prikkene og velg **Slett**.
2. Fjern en eventuell `sia_dc09:`-blokk fra `configuration.yaml`. Ellers hentes den inn igjen ved neste omstart.
3. Fjern integrasjonen i HACS, eller slett mappen `/config/custom_components/sia_dc09`.
4. Slett filene `/config/.storage/sia_dc09.queue.*`. De inneholder køen og sekvensnummeret.
5. Start Home Assistant på nytt.
