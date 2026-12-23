<p align="center"><img src="custom_components/sia_dc09/brand/icon.png" alt="SIA DC-09-gateway" width="128"></p>

# SIA DC-09-gateway for Home Assistant

Egen integrasjon (custom integration) som gjør Home Assistant til en **SIA DC-09-sender**. Alarmhendelser fra **Konnected Alarm Panel Pro** (ESPHome-soner) og et alarmpanel i Home Assistant (anbefalt: **Alarmo**) sendes over IP til en ekstern alarmsentral.

```
Konnected Pro (soner) ─► Home Assistant ─► Alarmo (tilkobling/frakobling/utløst)
                              │
                              └─► sia_dc09 ──TCP/UDP──► Alarmsentral (primær / backup)
```

Merk: Home Assistants innebygde **SIA**-integrasjon er en *mottaker*. Den lar alarmpaneler sende til Home Assistant. Denne integrasjonen gjør det motsatte: den sender fra Home Assistant.

## Funksjoner

- ANSI/SIA DC-09 over **TCP eller UDP**, med CRC-16, lengdefelt og tidsstempel i UTC
- Meldingsformat **SIA-DCS** eller **ADM-CID** (Contact ID)
- Valgfri **AES-128/192/256-kryptering** (CBC). Nøkkelen kan oppgis som tekst (ascii) eller hex
- Venter på **ACK** og håndterer NAK og DUH. Prøver på nytt og bytter til **backup-mottaker** ved feil
- **Lagret kø**: hendelser som ikke ble levert, tas vare på over omstart og sendes i riktig rekkefølge
- **Linjeovervåking** med `NULL`-meldinger og **periodisk testrapport** (RP / CID 602)
- Sender automatisk hendelser fra alarmpanelet: tilkobling borte/hjemme, frakobling, innbrudd per sone, gjenoppretting og avbrudd
- **24-timerssoner**: brann, panikk, medisinsk, vann, gass, sabotasje, frost, varme, strømbrudd, lavt batteri og egendefinerte koder
- Rapporterer **feil på sone** (for eksempel at Konnected-kortet mister kontakten og entiteten blir `unavailable`)
- **Oppsett i grensesnittet** med tilkoblingstest, og en meny for heartbeat, brukere og soner
- **Statusenhet** med forbindelse, kø, siste hendelse, siste kvittering, aktiv mottaker og siste feil, pluss knapper for testrapport og heartbeat
- Tjenester: `sia_dc09.send_event`, `sia_dc09.send_test`, `sia_dc09.walk_test_start` og `sia_dc09.walk_test_stop`
- Gangtest som i SATEL INTEGRA: soner sender vanlige alarmkoder (objektet settes i test hos alarmsentralen) eller testkoder (BX/FX, CID 613/614)
- Varsel i Home Assistant når forbindelsen brytes eller en hendelse blir avvist


## Testmottak

Repoet har også et testmottak, **SIA DC-09 testmottak**, som kan installeres som app (tillegg) i Home Assistant. Det tar imot meldingene fra integrasjonen, viser dem på en nettside, og lar deg velge hvordan mottaket svarer. Slik tester du alarmoverføringen før du kobler til alarmsentralen. Se [dokumentasjonen for testmottaket](sia_dc09_testmottak/DOCS.md).

## Dokumentasjon

Fullstendig dokumentasjon ligger i mappen [`docs`](docs/01-oversikt.md):

| Del | Innhold |
| --- | --- |
| [Oversikt](docs/01-oversikt.md) | Hva integrasjonen gjør, krav, begrensninger og ordliste |
| [Installasjon](docs/02-installasjon.md) | HACS, manuell installasjon, oppdatering og avinstallering |
| [Konfigurasjon](docs/03-konfigurasjon.md) | Alle innstillinger, sonetyper og et komplett eksempel |
| [Bruk](docs/04-bruk.md) | Hva som sendes, status, varsler, tjenester og automasjoner |
| [Teknisk referanse](docs/05-teknisk-referanse.md) | Moduler, protokoll, kryptering, kø og hendelseslogikk |
| [Sikkerhet og drift](docs/06-sikkerhet-og-drift.md) | Trusler, anbefalinger, drift, godkjenning og testplan |
| [Feilsøking](docs/07-feilsoking.md) | Vanlige feil og hvordan de løses |
| [Dokumentasjon for alarmsentral](docs/08-dokumentasjon-for-alarmsentral.md) | Dokumentpakke for godkjenning: beskrivelse, skjemaer, egenvurdering og testprotokoll |
| [Endringslogg](docs/09-endringslogg.md) | Hva som er endret i hver versjon |

## Installasjon

Integrasjonen krever Home Assistant 2024.12 eller nyere.

### Med HACS (anbefalt)

1. Åpne **HACS** i Home Assistant.
2. Trykk på de tre prikkene øverst til høyre og velg **Egendefinerte repoer** (Custom repositories).
3. Lim inn `https://github.com/jansog/ha-sia-dc09`, velg typen **Integrasjon** og trykk **Legg til**.
4. Søk etter **SIA DC-09 Transmitter** i HACS, åpne den og trykk **Last ned**.
5. Start Home Assistant på nytt.
6. Gå til **Innstillinger → Enheter og tjenester → Legg til integrasjon** og søk etter **SIA DC-09**.

Nye versjoner dukker deretter opp som oppdateringer i Home Assistant.

### Manuelt

Kopier mappen `custom_components/sia_dc09` til `/config/custom_components/sia_dc09`, for eksempel med tillegget Samba share. Start deretter Home Assistant på nytt.

## Oppsett i grensesnittet

**Første skjermbilde (tilkobling):** Her fyller du inn opplysningene fra alarmsentralen:

| Felt | Forklaring |
|---|---|
| Mottakerserver og port | IP-adresse eller vertsnavn til sentralens DC-09-mottaker |
| Reservemottaker og port | Valgfritt. Brukes når primærmottakeren ikke svarer |
| Transport | TCP eller UDP |
| Meldingsformat | SIA-DCS eller ADM-CID (Contact ID) |
| Objektnummer | Kontonummeret, 3–16 hex-tegn |
| Mottakernummer og linjeprefiks | R- og L-feltene, hvis sentralen bruker dem |
| AES-nøkkel og nøkkelformat | 16/24/32 tegn (ascii) eller hex. Tomt betyr ukryptert |
| Test forbindelsen | Sender en heartbeat og lagrer bare hvis sentralen svarer med ACK |

**Konfigurer (menyen):** Velg **Konfigurer** på integrasjonen for å få opp disse valgene:

- **Tilkobling**: endre server, objektnummer eller AES-nøkkel. Forbindelsen testes på nytt.
- **Heartbeat og tidsinnstillinger**: heartbeat-intervall (NULL), testrapport, ventetid på ACK og antall forsøk.
- **Alarmpanel og brukere**: velg Alarmo-panelet, område og brukere. Skriv én bruker per linje, `Ola=1`.
- **Legg til sone**, og **Endre eller slett sone**: velg sensor, sonenummer og type (innbrudd, brann, vann og så videre).
- **Lagre og lukk**: integrasjonen starter på nytt med de nye innstillingene. Hendelser i kø blir ikke borte.

## Status

Integrasjonen lager en enhet med disse entitetene:

| Entitet | Viser |
|---|---|
| Forbindelse | På/av. Attributtene viser siste feil og aktiv mottaker |
| Hendelser i kø | Antall hendelser som ikke er kvittert ennå |
| Siste hendelse | For eksempel «Tilkoblet (armed_away) av Ola» |
| Siste kvittering | Tidspunktet for siste ACK fra sentralen |
| Aktiv mottaker | Primær eller reserve |
| Siste feil | Feilmeldingen fra siste mislykkede forsøk |
| Send testrapport (knapp) | Legger RP / CID 602 i køen |
| Send heartbeat nå (knapp) | Sender NULL med en gang |

Du kan også laste ned diagnostikk fra integrasjonssiden. AES-nøkkelen er da fjernet.

Eksempel på dashbordkort (tilpass entitets-ID-ene til dine):

```yaml
type: entities
title: Alarmsentral
entities:
  - entity: binary_sensor.alarmsentral_1234_127_0_0_1_forbindelse
  - entity: sensor.alarmsentral_1234_127_0_0_1_siste_hendelse
  - entity: sensor.alarmsentral_1234_127_0_0_1_siste_kvittering
  - entity: sensor.alarmsentral_1234_127_0_0_1_hendelser_i_ko
  - entity: button.alarmsentral_1234_127_0_0_1_send_testrapport
```

Den enkleste måten er å åpne enheten under **Enheter og tjenester** og velge **Legg til i dashbord**.

## YAML (eldre oppsett)

En eksisterende `sia_dc09:`-blokk i `configuration.yaml` blir importert automatisk én gang. Deretter kan du fjerne den og styre alt fra grensesnittet.

<details><summary>YAML-eksempel</summary>

```yaml
sia_dc09:
  account: "1234"
  protocol: SIA-DCS
  encryption_key: !secret sia_dc09_key
  primary: {host: 203.0.113.10, port: 12000}
  backup: {host: 203.0.113.20, port: 12000}
  supervision_interval: 90
  test_report_interval: 86400
  alarm_panel: alarm_control_panel.alarmo
  users: {Ola: 1}
  zones:
    - {entity_id: binary_sensor.konnected_inngangsdor, zone: 1}
    - {entity_id: binary_sensor.konnected_royk_gang, zone: 10, type: fire}
```
</details>

## Hva som sendes

| Hendelse i Home Assistant | SIA-DCS | ADM-CID |
|---|---|---|
| Tilkoblet borte / ferie / egendefinert | `CL` + bruker | `3401` + bruker |
| Tilkoblet hjemme / natt | `NL` + bruker | `3441` + bruker |
| Frakoblet (fra tilkoblet, inngangsforsinkelse eller utløst) | `OP` + bruker | `1401` + bruker |
| Alarmo `triggered` | `BA` per sone som utløste | `1130`/`1131`/`1132`/`1134`/`1135` per sone, etter sonetype |
| Utløst → avsluttet | `BH` per sone | `3130` osv. per sone |
| Innbrudd 24 t | `BA` / `BH` | `1133` / `3133` |
| Utløst → frakoblet | `BC` + bruker (avbrutt) | `1406` + bruker |
| Brann på / av | `FA` / `FH` | `1110` / `3110` (røyk `1111`, varme `1114`) |
| Panikk hørbar / stille | `PA` / `PH` | `1123` / `1122` |
| Medisinsk | `MA` / `MH` | `1100` / `3100` |
| Vann | `WA` / `WH` | `1154` / `3154` |
| Gass | `GA` / `GH` | `1151` / `3151` |
| Sabotasje | `TA` / `TR` | `1137` / `3137` |
| Frost / varme | `ZA`/`ZH`, `KA`/`KH` | `1159`, `1158` |
| Strømbrudd / lavt batteri | `AT`/`AR`, `YT`/`YR` | `1301`, `1302` |
| Sone `unavailable` | `BT`/`FT`/`UT` (gjenoppr. `BJ`/`FJ`/`UJ`) | `1380`/`1373` |
| Testrapport | `RP` | `1602` |
| Gangtest start / slutt | `TS` / `TE` | `1607` / `3607` |
| Sone i gangtest | Sonens alarmkode, eller `BX` / `FX` / `GX` / `TX` med testkoder | Sonens kode, eller `1613` / `1614` / `1611` / `1615` |
| Linjeovervåking | `NULL` | `NULL` |

Innbruddssoner rapporteres bare gjennom alarmpanelet. Da blir inngangsforsinkelse og tilkoblingsstatus fra Alarmo respektert. Sonene som utløste, hentes fra Alarmo-attributtet `open_sensors`. Hvis det mangler, brukes innbruddssonene som er aktive.

## Tjenester og automasjoner

```yaml
# Panikkknapp i dashbordet eller fra en fjernkontroll
action: sia_dc09.send_event
data:
  sia_code: PA        # brukes ved SIA-DCS
  cid_event: 120      # brukes ved ADM-CID
  cid_qualifier: 1
  zone: 99
  description: Panikk fra dashbord
```

```yaml
# Varsle på telefonen hvis forbindelsen til sentralen er nede i mer enn 5 minutter
automation:
  - alias: Alarmsentral nede
    triggers:
      - trigger: state
        entity_id: binary_sensor.alarmsentral_forbindelse
        to: "off"
        for: "00:05:00"
    actions:
      - action: notify.mobile_app_telefon
        data:
          message: "Mistet forbindelsen til alarmsentralen: {{ state_attr('binary_sensor.alarmsentral_forbindelse','last_error') }}"
```

## Test før du kobler til sentralen

Med testmottakeren kan du kjøre en enkel DC-09-mottaker på en PC eller i en container. Den viser alle meldinger og svarer med ACK:

```bash
pip install cryptography
python3 tools/test_receiver.py --port 12000 --key 0123456789ABCDEF
```

Legg inn PC-ens IP-adresse som mottakerserver, og koble Alarmo til og fra. Du skal da se `CL`, `OP`, `NULL` og så videre i terminalen. Du kan også slå på feilsøkingslogg:

```yaml
logger:
  logs:
    custom_components.sia_dc09: debug
```

## Viktig om drift og godkjenning

- **Klokke**: DC-09-mottakere avviser meldinger når tidsstempelet avviker mer enn +20/−40 sekunder (NAK). Home Assistant må ha riktig tid med NTP. Dette gjelder særlig ved kryptering.
- **Alarmsentralen må godta oppsettet.** Mange norske sentraler og forsikringsselskaper krever FG-godkjent alarmutstyr. Home Assistant med Konnected er ikke FG-godkjent. Avklar med sentralen og forsikringsselskapet om de tar imot hendelser fra en slik sender, og hva det betyr for forsikringen.
- **Robusthet**: Bruk UPS på Home Assistant, Konnected og ruteren. Vurder også en 4G-ruter som reserveforbindelse. Uten strøm og nett kommer ingen alarm fram. Overvåkingen (NULL) gjør at sentralen oppdager dette.
- Integrasjonen er testet mot en uavhengig DC-09-implementasjon (pysiaalarm), men ikke mot en bestemt sentrals mottaker (Sur-Gard, Osborne-Hoffman, Patriot, Manitou og lignende). Kjør alltid en ende-til-ende-test sammen med sentralen før du tar systemet i bruk.

## Utvikling

```bash
pip install pytest pytest-homeassistant-custom-component
python3 -m pytest -p no:homeassistant tests/test_protocol.py
python3 -m pytest --force-enable-socket tests/test_integration.py
```
