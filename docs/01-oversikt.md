# SIA DC-09-gateway – dokumentasjon

Dette er dokumentasjonen for `sia_dc09` versjon 1.2.2. Integrasjonen sender alarmhendelser fra Home Assistant til en ekstern alarmsentral med SIA DC-09 over IP.

## Innhold

| Fane | For hvem | Hva den dekker |
| --- | --- | --- |
| [Oversikt](01-oversikt.md) | Alle | Hva integrasjonen gjør, krav, begrensninger og ordliste |
| [Installasjon](02-installasjon.md) | Den som installerer | HACS, manuell installasjon, oppdatering og avinstallering |
| [Konfigurasjon](03-konfigurasjon.md) | Den som installerer | Alle innstillinger, sonetyper og et komplett eksempel |
| [Bruk](04-bruk.md) | Brukere | Hva som sendes, status, varsler, tjenester og automasjoner |
| [Teknisk referanse](05-teknisk-referanse.md) | Utviklere og revisorer | Moduler, protokoll, kryptering, kø og hendelseslogikk |
| [Sikkerhet og drift](06-sikkerhet-og-drift.md) | Eier og driftsansvarlig | Trusler, anbefalinger, drift, godkjenning og testplan |
| [Feilsøking](07-feilsoking.md) | Alle | Vanlige feil og hvordan de løses |
| [Dokumentasjon for alarmsentral](08-dokumentasjon-for-alarmsentral.md) | Eier og alarmsentral | Dokumentpakke for godkjenning: beskrivelse, skjemaer, egenvurdering og testprotokoll |
| [Endringslogg](09-endringslogg.md) | Alle | Hva som er endret i hver versjon |

## Hva integrasjonen gjør

Integrasjonen gjør Home Assistant til en sender av alarmmeldinger. Den leser tilstanden til et alarmpanel (anbefalt: Alarmo) og sensorer (for eksempel fra Konnected Alarm Panel Pro). Hendelsene sendes som SIA DC-09-meldinger til alarmsentralens mottaker.

Den gjør dette:

- Sender tilkobling, frakobling, innbrudd, gjenoppretting og avbrudd fra alarmpanelet, med brukernummer.
- Sender døgnsoner direkte: brann, panikk, medisinsk, vann, gass, sabotasje, frost, varme, strømbrudd, lavt batteri og egendefinerte koder.
- Melder feil når en sensor blir utilgjengelig, og når den kommer tilbake.
- Venter på kvittering (ACK), prøver på nytt og går over til reservemottakeren ved feil.
- Tar vare på hendelser som ikke er levert, også over omstart.
- Sender heartbeat (linjetest) og periodiske testrapporter.
- Viser status i Home Assistant og varsler når forbindelsen brytes.

Den gjør ikke dette:

- Den er ikke et alarmpanel. Tilkobling, inngangsforsinkelse og sirene styres av Alarmo eller et annet panel.
- Den tar ikke imot meldinger fra andre alarmpaneler. Til det finnes Home Assistants innebygde SIA-integrasjon.
- Den sender ikke over mobilnett, SMS eller telefonlinje, bare over nettverket Home Assistant er koblet til.

## Krav

| Område | Krav |
| --- | --- |
| Home Assistant | Versjon 2024.12 eller nyere. HACS for enkel installasjon og oppdatering |
| Alarmpanel | Et `alarm_control_panel` i Home Assistant. Alarmo anbefales, fordi det oppgir bruker og utløsende sensorer |
| Sensorer | Binære sensorer, for eksempel Konnected Alarm Panel Pro med ESPHome |
| Nettverk | Utgående TCP eller UDP fra Home Assistant til alarmsentralens IP-adresse og port |
| Klokke | Riktig tid via NTP. Avvik på mer enn rundt 20 sekunder kan gi avviste meldinger |
| Alarmsentral | En mottaker for SIA DC-09 (SIA-DCS eller ADM-CID), og en avtale om å ta imot meldingene |

## Begrensninger og ansvar

Integrasjonen er ikke sertifisert, og Home Assistant med Konnected er ikke FG-godkjent alarmutstyr. Mange norske alarmsentraler og forsikringsselskaper krever FG-godkjenning. Avklar med begge før anlegget tas i bruk.

- **Pålitelighet:** Uten strøm eller nett hos Home Assistant når ingen alarm fram. Heartbeat gjør at sentralen oppdager bruddet.
- **Testing:** Koden er testet mot en uavhengig DC-09-implementasjon (pysiaalarm) og i Home Assistant. Den er ikke testet mot en bestemt sentrals mottaker, og ingen uavhengig har gått gjennom den.
- **Ingen garanti:** Programvaren leveres som den er. Ansvaret for at anlegget fungerer, ligger hos eieren. Kjør alltid en full test sammen med alarmsentralen (se [Sikkerhet og drift](06-sikkerhet-og-drift.md)).

## Ordliste

| Begrep | Betydning |
| --- | --- |
| ACK | Kvittering fra mottakeren om at meldingen er mottatt |
| ADM-CID | Contact ID-format i DC-09: tresifrede hendelseskoder med kvalifikator, område og sone |
| AES | Krypteringsmetoden DC-09 bruker, med nøkkel på 128, 192 eller 256 biter |
| Alarmsentral | Mottaket som tar imot og følger opp alarmer, også kalt ARC |
| DUH | Svar fra mottakeren om at meldingen ikke ble forstått |
| Heartbeat | Linjetest som sendes jevnlig, se NULL |
| Linjeprefiks (L) | Felt i DC-09 som sentralen kan bruke til å skille linjer eller kunder |
| Mottakernummer (R) | Felt i DC-09 som angir mottakeren hos sentralen |
| NAK | Svar fra mottakeren om at tidsstempelet ble avvist |
| NULL | Melding uten innhold som brukes som linjetest |
| Objektnummer | Kontonummeret som identifiserer anlegget hos sentralen, 3–16 hex-tegn |
| SIA DC-09 | Standard for å sende alarmmeldinger over IP |
| SIA-DCS | SIA-format i DC-09: to bokstaver per hendelse, for eksempel BA for innbrudd |
| Døgnsone | Sone som alltid er aktiv, uansett om anlegget er tilkoblet |

## Versjon, kildekode og lisens

- **Versjon:** 1.2.2
- **Kildekode:** [github.com/jansog/ha-sia-dc09](https://github.com/jansog/ha-sia-dc09)
- **Feil og ønsker:** [Issues på GitHub](https://github.com/jansog/ha-sia-dc09/issues)
- **Lisens:** Ikke valgt. Uten lisens har andre ikke lov til å bruke eller endre koden. Legg til en lisensfil, for eksempel MIT, hvis andre skal kunne bruke den.
