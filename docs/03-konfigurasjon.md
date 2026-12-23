# Konfigurasjon

Alt settes opp i grensesnittet: først et oppsettsskjema for tilkoblingen, deretter menyen **Konfigurer** på integrasjonen. Endringer tas i bruk når du velger **Lagre og lukk**. Integrasjonen starter da på nytt, og hendelser i køen beholdes.

## Før du starter

Få disse opplysningene fra alarmsentralen:

- [ ] IP-adresse eller vertsnavn og port til primærmottakeren
- [ ] IP-adresse og port til reservemottakeren, hvis de har en
- [ ] TCP eller UDP
- [ ] Meldingsformat: SIA-DCS eller ADM-CID (Contact ID)
- [ ] Objektnummer (kontonummer)
- [ ] Mottakernummer (R) og linjeprefiks (L), hvis de bruker dem
- [ ] AES-nøkkel, og om den er tekst eller hex
- [ ] Hvor ofte heartbeat og testrapport skal sendes
- [ ] Sonenumre og brukernumre de forventer
- [ ] Om de godtar utstyr som ikke er FG-godkjent

## Tilkobling

Feltene vises i oppsettsskjemaet og under **Konfigurer → Tilkobling**.

| Felt | Gyldige verdier | Standard | Forklaring |
| --- | --- | --- | --- |
| Mottakerserver | IP-adresse eller vertsnavn | – | Primærmottakeren hos sentralen |
| Port | 1–65535 | 12000 | Porten til primærmottakeren |
| Reservemottaker | IP-adresse eller vertsnavn | Ingen | Brukes når primærmottakeren ikke svarer |
| Port, reservemottaker | 1–65535 | Samme som primær |  |
| Transport | TCP eller UDP | TCP | TCP gir en ny forbindelse per melding |
| Meldingsformat | SIA-DCS eller ADM-CID | SIA-DCS | Avgjør hvilke koder som sendes |
| Objektnummer | 3–16 hex-tegn (0–9, A–F) | – | Gjøres om til store bokstaver |
| Mottakernummer (R) | 1–6 hex-tegn | Ingen | Utelates fra meldingen når feltet er tomt |
| Linjeprefiks (L) | 1–6 hex-tegn | 0 |  |
| AES-nøkkel | 16, 24 eller 32 byte | Tom = ukryptert | Lengden avgjør AES-128, -192 eller -256 |
| Nøkkelformat | ASCII eller hex | ASCII | Hex: 32, 48 eller 64 tegn |
| Test forbindelsen | På eller av | På | Sender heartbeat til hver mottaker og lagrer bare ved ACK |

Samme objektnummer og primærmottaker kan bare settes opp én gang. Flere alarmsentraler eller objektnumre settes opp som flere integrasjoner.

## Heartbeat og tidsinnstillinger

| Felt | Gyldige verdier | Standard | Forklaring |
| --- | --- | --- | --- |
| Heartbeat-intervall | 0–604800 s | 90 s | Sekunder mellom NULL-meldinger når køen er tom. 0 slår det av |
| Intervall for testrapport | 0–604800 s | 86400 s | Sekunder mellom testrapporter (RP / CID 602). 0 slår det av |
| Ventetid på kvittering | 1–60 s | 10 s | Hvor lenge den venter på forbindelse og på ACK, hver for seg |
| Forsøk per mottaker | 1–10 | 3 | Forsøk før den går videre til reservemottakeren |

Heartbeat-intervallet må være kortere enn tiden sentralen venter før den melder linjebrudd. Avtal verdien med sentralen. Heartbeat utsettes når en annen melding nettopp er kvittert.

## Alarmpanel og brukere

| Felt | Gyldige verdier | Standard | Forklaring |
| --- | --- | --- | --- |
| Alarmpanel | En `alarm_control_panel`-entitet | Ingen | Tilkobling, frakobling og innbrudd leses herfra |
| Område (partisjon) | 0–99 | 1 | Sendes med alle hendelser |
| Brukere | Én per linje: `navn=nummer` | Ingen | Brukernummer 0–999 i til- og frakoblingsmeldinger |
| Send melding ved oppstart | På eller av | Av | Sender RR / CID 305 når integrasjonen starter |
| Send sonefeil ved utilgjengelig | På eller av | På | Sender feil når en sensor blir `unavailable` |
| Koder ved gangtest | Vanlige alarmkoder eller testkoder | Vanlige alarmkoder | Se «Gangtest» under Bruk. Med vanlige alarmkoder må alarmsentralen sette objektet i test først |

Navnet på hver bruker må være likt brukernavnet i Alarmo. Store og små bokstaver spiller ingen rolle. Er navnet ukjent, sendes brukernummer 0. Er feltet `changed_by` i panelet et tall, brukes det tallet.

## Soner og sonetyper

Soner legges til under **Konfigurer → Legg til sone** og endres eller slettes under **Endre eller slett sone**.

| Felt | Gyldige verdier | Forklaring |
| --- | --- | --- |
| Sensor | `binary_sensor`, `input_boolean` eller `switch` | Hver sensor kan bare være én sone |
| Sonenummer | 0–999 | Hvert nummer kan bare brukes én gang |
| Sonetype | Se tabellen under | Standard er innbrudd |
| Inverter | På eller av | På: tilstanden av betyr alarm |
| Egen SIA-kode for alarm | To bokstaver | Overstyrer koden for typen |
| Egen SIA-kode for gjenoppretting | To bokstaver | Overstyrer koden for typen |
| Egen Contact ID-kode | 0–999 | Overstyrer koden for typen |

Innbruddssonene (momentan, inngang/utgang, innvendig, skallsikring og dag/natt) sendes bare gjennom alarmpanelet, slik at inngangsforsinkelsen blir respektert. Alle andre typer, også «Innbrudd – 24 t», er døgnsoner og sendes direkte når sensoren endrer seg.

Contact ID-kodene følger det SATEL INTEGRA sender for tilsvarende sonetype. Velg samme type som sonen hadde i INTEGRA 32, så får alarmsentralen de samme kodene som før.

| Sonetype | SIA alarm / gjenoppretting | Contact ID | SIA feil / feil borte | CID feil |
| --- | --- | --- | --- | --- |
| Innbrudd (momentan) | BA / BH (via panelet) | 130 | BT / BJ | 380 |
| Innbrudd – inngang/utgang | BA / BH (via panelet) | 134 | BT / BJ | 380 |
| Innbrudd – innvendig | BA / BH (via panelet) | 132 | BT / BJ | 380 |
| Innbrudd – skallsikring | BA / BH (via panelet) | 131 | BT / BJ | 380 |
| Innbrudd – dag/natt | BA / BH (via panelet) | 135 | BT / BJ | 380 |
| Innbrudd – 24 t | BA / BH (alltid) | 133 | BT / BJ | 380 |
| Brann | FA / FH | 110 | FT / FJ | 373 |
| Brann – røyk | FA / FH | 111 | FT / FJ | 373 |
| Brann – varme | FA / FH | 114 | FT / FJ | 373 |
| Panikk/overfall – hørbar | PA / PH | 123 | UT / UJ | 380 |
| Panikk/overfall – stille | PA / PH | 122 | UT / UJ | 380 |
| Medisinsk | MA / MH | 100 | UT / UJ | 380 |
| Vannlekkasje | WA / WH | 154 | UT / UJ | 380 |
| Gass | GA / GH | 151 | UT / UJ | 380 |
| Sabotasje | TA / TR | 137 | UT / UJ | 380 |
| Frost | ZA / ZH | 159 | UT / UJ | 380 |
| Varme | KA / KH | 158 | UT / UJ | 380 |
| Strømbrudd (230 V) | AT / AR | 301 | UT / UJ | 380 |
| Lavt batteri | YT / YR | 302 | UT / UJ | 380 |
| Egendefinert | Egne koder (påkrevd) | Egen kode (påkrevd) | UT / UJ | 380 |

I Contact ID sendes kvalifikator 1 for alarm og 3 for gjenoppretting. For en strømsensor med `device_class: power` betyr på at strømmen er der, så slå på **Inverter**.

## Eksempel på et komplett oppsett

En enebolig med Konnected Alarm Panel Pro, Alarmo og to brukere. Sentralen bruker SIA-DCS over TCP med AES-128.

| Innstilling | Verdi |
| --- | --- |
| Mottakerserver og port | 203.0.113.10, 12000 |
| Reservemottaker og port | 203.0.113.20, 12000 |
| Meldingsformat og transport | SIA-DCS, TCP |
| Objektnummer | 1234 |
| AES-nøkkel | 16 tegn, ASCII |
| Heartbeat og testrapport | 90 s og 86400 s |
| Alarmpanel | `alarm_control_panel.alarmo` |
| Brukere | `Ola=1` og `Kari=2` |

| Sone | Sensor | Type | Inverter |
| --- | --- | --- | --- |
| 1 | `binary_sensor.konnected_inngangsdor` | Innbrudd | Av |
| 2 | `binary_sensor.konnected_bevegelse_stue` | Innbrudd | Av |
| 10 | `binary_sensor.konnected_royk_gang` | Brann | Av |
| 11 | `binary_sensor.konnected_vann_kjeller` | Vannlekkasje | Av |
| 20 | `binary_sensor.konnected_sabotasje` | Sabotasje | Av |
| 30 | `binary_sensor.konnected_strom` | Strømbrudd | På |

Adressene i eksempelet er dokumentasjonsadresser. Bruk de du får fra sentralen.
