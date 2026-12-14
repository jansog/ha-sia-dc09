# Teknisk referanse

Integrasjonen er skrevet i Python, rundt 1500 linjer, og bruker bare Home Assistant og biblioteket `cryptography`, som følger med Home Assistant. Den åpner nettverksforbindelser bare til mottakerne som er satt opp.

## Arkitektur og moduler

![Alarmhendelser går fra sensorene via Home Assistant til alarmsentralen](images/arkitektur.png)

| Fil | Ansvar |
| --- | --- |
| `protocol.py` | DC-09-rammer: bygging, CRC-16, lengde, tidsstempel, AES og tolkning. Ingen avhengighet til Home Assistant |
| `transmitter.py` | Sender én melding over TCP eller UDP, venter på svar, kontrollerer kvitteringen og prøver reservemottakeren |
| `gateway.py` | Kø, lagring, sekvensnumre, heartbeat, testrapport og reglene for alarmpanel og soner |
| `config_flow.py` | Oppsettsskjema, tilkoblingstest og Konfigurer-menyen |
| `helpers.py` | Slår sammen innstillinger, validerer felt og bygger senderen |
| `__init__.py` | Oppstart, avslutning, tjenester og import av YAML |
| `entity.py`, `binary_sensor.py`, `sensor.py`, `button.py` | Enheten og statusentitetene |
| `diagnostics.py` | Nedlastbar diagnostikk der AES-nøkkelen er fjernet |
| `const.py` | Konstanter, standardverdier og kodetabeller |
| `translations/` | Tekster på norsk bokmål og engelsk |

## En hendelses livsløp

![En hendelse forlater køen først når en gyldig kvittering er mottatt](images/hendelsens-livslop.png)

Hendelsen lagres før den sendes, så den overlever en omstart. Den blir liggende først i køen til en gyldig kvittering kommer, og hendelsene bak den venter.

## DC-09-rammeformat

Hver melding er én ramme med linjeskift (LF) først og vognretur (CR) sist:

```text
<LF><CRC><0LLL>"<ID>"<SEQ>[R<mottaker>]L<prefiks>#<konto>[<data>]<tidsstempel><CR>
```

Eksempel uten kryptering, innbrudd i sone 1 i område 1:

```text
"SIA-DCS"0042L0#1234[#1234|Nri1/BA001]_14:12:04,12-14-2026
```

| Felt | Innhold |
| --- | --- |
| CRC | CRC-16/ARC (polynom 0x8005, speilet, startverdi 0) som 4 hex-tegn. Regnes fra første anførselstegn til og med tidsstempelet |
| Lengde | `0` fulgt av lengden på samme del som 3 hex-tegn |
| ID | `SIA-DCS`, `ADM-CID` eller `NULL`. Med kryptering: `*SIA-DCS` og så videre |
| SEQ | Sekvensnummer 0001–9999. Samme nummer ved nye forsøk på samme hendelse |
| R, L, # | Mottakernummer (utelates hvis tomt), linjeprefiks og objektnummer |
| Data, SIA-DCS | `#konto\|Nri<område>/<kode><sone med 3 sifre>` |
| Data, ADM-CID | `#konto\|<kvalifikator><hendelse> <område med 2 sifre> <sone med 3 sifre>`, for eksempel `1130 01 001` |
| Tidsstempel | `_TT:MM:SS,MM-DD-ÅÅÅÅ` i UTC. Sendes alltid |

## Kryptering

Krypteringen følger DC-09: AES i CBC-modus med en initialiseringsvektor av bare nuller.

1. Klarteksten er `<fyll>|<data>]<tidsstempel>`.
2. Fyllet er tilfeldige bokstaver og tall, valgt med en kryptografisk sikker generator. Lengden gjør at teksten går opp i blokker på 16 byte.
3. Resultatet sendes som store hex-tegn etter `[`, og ID-en får `*` foran.

Nøkkelen kan være 16, 24 eller 32 byte (AES-128, -192 eller -256), oppgitt som tekst eller hex. Det tilfeldige fyllet gjør at like meldinger ser forskjellige ut. Krypteringen beviser likevel ikke hvem som sendte meldingen, fordi DC-09 ikke har noen meldingssignatur.

## Kontroll av kvitteringer

Svaret fra mottakeren må ha gyldig CRC og lengde. Deretter avgjør typen svar hva som skjer:

| Svar | Hva gatewayen gjør |
| --- | --- |
| ACK som består kontrollene under | Hendelsen er levert og fjernes fra køen |
| ACK som ikke består | Regnes som et mislykket forsøk. Årsaken vises under Siste feil |
| NAK | Mottakeren avviste tidsstempelet. Nytt forsøk med nytt tidsstempel |
| DUH | Mottakeren forstod ikke meldingen. Hendelsen blir liggende i køen og sendes på nytt |
| Ingen eller ugyldig svar | Regnes som et mislykket forsøk |

En ACK må bestå disse kontrollene:

- Sekvensnummeret er det samme som i meldingen.
- Objektnummeret, hvis det er med, er det samme som i oppsettet.
- Med kryptering på: kvitteringen er kryptert med samme nøkkel.
- Med kryptering på: tidsstempelet er med og avviker høyst 120 sekunder fra klokken i Home Assistant. Det hindrer at en gammel kvittering spilles av på nytt.

DUH og NAK er alltid ukryptert og kan derfor forfalskes. Ingen av dem fører til at en hendelse slettes.

## Gjentak, reservemottaker og kø

Hendelser sendes én og én, i den rekkefølgen de oppstod. Neste hendelse sendes først når den forrige er kvittert.

1. Hver hendelse prøves mot primærmottakeren så mange ganger som innstillingen **Forsøk per mottaker** sier, med 1 sekund mellom.
2. Hvert forsøk venter opptil **Ventetid på kvittering** både på forbindelsen og på svaret.
3. Deretter prøves reservemottakeren på samme måte.
4. Mislykkes alt, venter gatewayen før den prøver igjen: 10, 20, 40, 80, 160 og deretter 300 sekunder.
5. Hendelsen blir liggende først i køen til den er kvittert. Ventetiden starter på nytt etter en vellykket sending.

Et nytt forsøk får nytt tidsstempel og nytt tilfeldig fyll, men samme sekvensnummer. Heartbeat sendes bare når køen er tom, med ett forsøk per mottaker. Mislykkes den, prøves den igjen etter 30 sekunder, eller etter heartbeat-intervallet hvis det er kortere.

## Regler for alarmpanelet

Gatewayen reagerer på endringer i tilstanden til alarmpanelet. Endringer til eller fra `unavailable` og `unknown` ignoreres, og det samme gjelder tilstanden panelet får ved oppstart.

| Fra | Til | Sendes |
| --- | --- | --- |
| `disarmed` eller `arming` | `armed_away`, `armed_vacation` eller `armed_custom_bypass` | CL / 3401 + bruker |
| `disarmed` eller `arming` | `armed_home` eller `armed_night` | NL / 3441 + bruker |
| Én tilkoblet tilstand | En annen tilkoblet tilstand | CL eller NL for den nye tilstanden |
| Tilkoblet, `pending` eller `triggered` | `disarmed` | OP / 1401 + bruker |
| Hva som helst | `triggered` | BA / 1130 for hver sone som utløste |
| `triggered` | Hva som helst | BH / 3130 for hver sone som utløste |
| `triggered` | `disarmed` | I tillegg BC / 1406 + bruker før OP |
| `pending` eller `triggered` | Tilkoblet | Ingen tilkoblingsmelding |

Sonene som utløste, hentes fra Alarmo-attributtet `open_sensors`. Mangler det, brukes innbruddssonene som er aktive. Finnes ingen, sendes sone 0. Brukernummeret hentes fra attributtet `changed_by` (se [Konfigurasjon](03-konfigurasjon.md)).

## Regler for soner

- **Utilgjengelig:** Når en sone blir `unavailable`, sendes feilkoden for typen. Når den kommer tilbake, sendes koden for at feilen er borte. Dette gjelder alle typer og kan slås av.
- **Innbrudd:** Sendes bare via alarmpanelet. Sensoren selv sender ingen alarm.
- **Døgnsoner:** Alarm sendes når sensoren blir aktiv, og gjenoppretting når den blir normal igjen. Aktiv betyr `on`, eller `off` når **Inverter** er på.
- **Oppstart:** Tilstanden sensorene har ved oppstart, utløser ingen melding.
- **Kun endringer:** Endringer i attributter uten endret tilstand sendes ikke.

Gatewayen har ingen grense for gjentatte hendelser. En sensor som slår av og på hele tiden, sender derfor én melding per endring.

## Lagring og data

| Data | Hvor | Innhold |
| --- | --- | --- |
| Innstillinger | `/config/.storage/core.config_entries` | Tilkobling, AES-nøkkel i klartekst, soner og brukere |
| Kø og sekvensnummer | `/config/.storage/sia_dc09.queue.<id>` | Hendelser som ikke er kvittert, og siste sekvensnummer |
| Logg | Home Assistants logg | Feil og advarsler. Med feilsøkingslogging også alle rammer som sendes og mottas |

Køen lagres hver gang en hendelse legges til eller fjernes. Sekvensnummeret etter heartbeat lagres etter 30 sekunder. Begge filene er med i sikkerhetskopier av Home Assistant.

## Tester

Testene ligger i mappen `tests/` i repoet. Alle 20 består i versjon 1.1.1.

| Testfil | Antall | Dekker |
| --- | --- | --- |
| `test_protocol.py` | 14 | CRC mot kjent verdi, rammer med og uten kryptering, ugyldig CRC, nøkkellengder, sending, reservemottaker og alle kontroller av kvitteringer |
| `test_integration.py` | 6 | Oppsettsskjema, validering, mislykket tilkoblingstest, Konfigurer-menyen, alle hendelser for begge formater, entiteter, knapper, import av YAML og diagnostikk |

```bash
pip install pytest pytest-homeassistant-custom-component
python3 -m pytest -p no:homeassistant tests/test_protocol.py
python3 -m pytest --force-enable-socket tests/test_integration.py
```

I tillegg er sendingen testet mot pysiaalarm, DC-09-biblioteket Home Assistants egen SIA-integrasjon bruker. Det er gjort over TCP og UDP, uten kryptering og med AES-128 og AES-256.
