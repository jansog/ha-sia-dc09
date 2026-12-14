# Dokumentasjon for alarmsentral

En alarmsentral vil vite hvordan anlegget er bygget, hvordan meldingene kommer fram, og hvem de skal varsle. Anlegget er ikke FG-godkjent, så send også med en ærlig egenvurdering mot standardene. Fanen er en dokumentpakke: noen deler er ferdig utfylt, resten er maler du fyller ut før du sender.

Pakken er tilpasset Sikkerhetsgruppen AS, som overvåker anlegget i dag. Anlegget var tidligere en Satel INTEGRA 32 og er byttet ut med Konnected Alarm Panel Pro og Home Assistant. Be Sikkerhetsgruppen om deres egne skjemaer, og bruk pakken som vedlegg.

## Før du sender: overgang fra Satel INTEGRA 32

Sentralen har fortsatt objektet registrert som et INTEGRA-anlegg. De får trolig meldinger om linjebrudd og manglende testrapporter, og boligen er sannsynligvis ikke overvåket nå.

- [ ] Ring Sikkerhetsgruppen og fortell at INTEGRA 32 er tatt ut. Avtal hva de skal gjøre med alarmer fra objektet til det nye anlegget er testet.
- [ ] Sjekk om INTEGRA-anlegget eller senderen var leid, og om avtalen må endres.
- [ ] Si fra til forsikringsselskapet, og spør om vilkår og rabatter er knyttet til det gamle anlegget.
- [ ] Hent de gamle innstillingene fra INTEGRA (tabellen under), eller be Sikkerhetsgruppen om dem.
- [ ] Fyll ut tabellen som kobler gamle soner til nye.

**To måter å gå videre på**

|  | A: Konnected og gatewayen | B: INTEGRA tilbake, koblet til Home Assistant |
| --- | --- | --- |
| Alarmpanel | Alarmo i Home Assistant | INTEGRA 32 |
| Sender til sentralen | `sia_dc09` (SIA DC-09) | INTEGRA via ETHM-1 Plus eller GPRS, som før |
| Home Assistant | Styrer alt | Får soner, tilkobling og automasjoner via den innebygde integrasjonen Satel Integra |
| Krav | Sentralen må godta DC-09 fra utstyr som ikke er godkjent | ETHM-1 Plus med fastvare 2.00 eller nyere |
| FG-godkjenning | Nei | Som før, hvis anlegget var FG-godkjent |
| Konnected | Sonekort for alle sensorer | Kan brukes til ekstra sensorer som ikke trenger å sendes til sentralen |

Alternativ B er den enkleste måten å beholde en eventuell godkjenning på. Spør Sikkerhetsgruppen og forsikringsselskapet hva hvert alternativ betyr for deg.

**Innstillinger fra INTEGRA 32**

Les dem av i DLOADX under **Overvåking**, eller be Sikkerhetsgruppen om dem. De viser hva sentralen tok imot før.

| Innstilling i INTEGRA | Verdi | Brukes til |
| --- | --- | --- |
| Rapporteringsformat (Contact ID, SIA osv.) |  | Meldingsformat i gatewayen |
| IP-format (SATEL eller SIA-IP) |  | Viser om mottakeren tar imot DC-09 fra før |
| Protokoll (TCP eller UDP) |  | Transport |
| Serveradresse og port, stasjon 1 og 2 |  | Primær- og reservemottaker |
| Identifikator og SIA-prefiks |  | Objektnummer |
| SIA-IP-konto |  | Objektnummer ved SIA-IP |
| Mottakernummer (R) og kontoprefiks (L) |  | Mottakernummer og linjeprefiks |
| SIA-IP-nøkkel og om den er hex |  | AES-nøkkel og nøkkelformat |
| Send tidsstempel og krypter data |  | Kontroll av at kryptering står likt |
| Overvåkingsintervall (ping) og testsending |  | Heartbeat og testrapport |

**Kobling fra gamle til nye soner**

Bruk de samme sonenumrene og brukernumrene som i INTEGRA der det går. Da stemmer sonelisten og tiltaksinstruksen hos sentralen fortsatt.

| Sone i INTEGRA | Navn i INTEGRA | Type i INTEGRA | Ny sone | Sensor i Home Assistant | Sonetype i gatewayen |
| --- | --- | --- | --- | --- | --- |
| 1 |  |  | 1 |  |  |
| 2 |  |  | 2 |  |  |
| 3 |  |  | 3 |  |  |
| 4 |  |  | 4 |  |  |

## Dokumentpakken

| Nr. | Dokument | Innhold | Status |
| --- | --- | --- | --- |
| 1 | Følgebrev | Melding om endret anlegg, spørsmål og oversikt over vedleggene | Mal, fyll ut |
| 2 | Systembeskrivelse | Hvordan anlegget og overføringen fungerer | Ferdig |
| 3 | Overføringsskjema | Objektnummer, format, adresser, kryptering og intervaller | Fyll ut sammen med sentralen |
| 4 | Hendelsesliste | Alle koder som kan sendes | Ferdig, se [Bruk](04-bruk.md) og [Konfigurasjon](03-konfigurasjon.md) |
| 5 | Soneliste | Sonenummer, type og plassering | Mal, fyll ut |
| 6 | Brukerliste | Brukernummer og navn | Mal, fyll ut |
| 7 | Kontaktpersoner og tiltaksinstruks | Hvem som varsles, og hva sentralen skal gjøre | Mal, fyll ut |
| 8 | Utstyrsliste og strømforsyning | Maskinvare, versjoner og batteritid | Mal, fyll ut |
| 9 | Egenvurdering | Samsvar med EN 50131, EN 50136 og FG-reglene | Ferdig, kontroller verdiene |
| 10 | Igangkjøringsprotokoll | Testresultater, signert av eier og sentral | Fyll ut under testen |
| 11 | Driftsansvar og personvern | Hvem som har ansvar, og hvilke data som deles | Fyll ut |

## 1. Følgebrev (mal)

Til: Sikkerhetsgruppen AS, alarmsentralen

Emne: Endring av alarmanlegg for objekt \[objektnummer\], \[adresse\]

Jeg er kunde hos dere med objektnummer \[objektnummer\]. Satel INTEGRA 32-anlegget er tatt ut og erstattet med Konnected Alarm Panel Pro og Home Assistant med Alarmo. Anlegget kan sende til dere med ANSI/SIA DC-09 over IP, med SIA-DCS eller Contact ID og AES-kryptering, gjennom integrasjonen `sia_dc09`.

Det nye anlegget er ikke FG-godkjent. Vedlagt er systembeskrivelse, egenvurdering mot EN 50131, EN 50136 og FG-reglene, soneliste med kobling til de gamle INTEGRA-sonene, brukerliste, kontaktpersoner og utstyrsliste.

Jeg ber om svar på dette:

- Tar dere imot SIA DC-09 fra et anlegg som ikke er FG-godkjent, og på hvilke vilkår?
- Hvilket format og hvilken mottaker brukte INTEGRA-anlegget mitt, og kan jeg bruke det samme objektnummeret?
- Hvilken adresse, port, transport (TCP eller UDP), hvilket meldingsformat og hvilken AES-nøkkel skal jeg bruke?
- Hvilket heartbeat-intervall krever dere, og hvor lenge venter dere før dere melder linjebrudd?
- Endres prisen for overvåking og utrykning, og hva koster utrykning ved falske alarmer?
- Anbefaler dere heller at INTEGRA settes tilbake og kobles til Home Assistant?
- Når kan vi gjøre en felles test?

Til det nye anlegget er testet, ber jeg dere om å \[ringe meg ved linjebrudd / ikke rykke ut ved linjebrudd\].

Med vennlig hilsen

\[navn, telefon, e-post\]

## 2. Systembeskrivelse

| Del | Beskrivelse |
| --- | --- |
| Sensorer | Kablede detektorer koblet til Konnected Alarm Panel Pro, som melder tilstanden til Home Assistant over lokalt nett (ESPHome) |
| Alarmpanel | Alarmo i Home Assistant styrer tilkobling, frakobling, inngangs- og utgangsforsinkelse og sirene |
| Sender | Integrasjonen `sia_dc09` i Home Assistant gjør tilstandsendringer om til DC-09-meldinger |
| Protokoll | ANSI/SIA DC-09 over \[TCP/UDP\], format \[SIA-DCS/ADM-CID\] |
| Kryptering | AES-\[128/192/256\] i CBC-modus etter DC-09. Kvitteringer må være kryptert med samme nøkkel |
| Kvittering | Hver melding må kvitteres med ACK. Uten ACK sendes den på nytt, også etter omstart |
| Reservemottaker | \[Ja/nei\]. Brukes når primærmottakeren ikke svarer |
| Overvåking | Heartbeat (NULL) hvert \[90\] sekund og testrapport hver \[24\] time |
| Sonefeil | Meldes når en sensor eller Konnected-kortet blir utilgjengelig |
| Nett | \[Fiber/kabel\] med \[4G-ruter som reserve / ingen reserve\] |
| Strøm | \[UPS-modell\] på Home Assistant, Konnected og ruter |

Arkitektur, rammeformat og regler for hendelser står i [Teknisk referanse](05-teknisk-referanse.md).

## 3. Overføringsskjema

Fyll ut sammen med sentralen. Verdiene legges inn under **Konfigurer → Tilkobling** og **Heartbeat og tidsinnstillinger**.

| Parameter | Verdi |
| --- | --- |
| Alarmsentral | Sikkerhetsgruppen AS |
| Objektnummer (kontonummer) | Samme som for INTEGRA: ja / nei, nytt: |
| Format INTEGRA brukte | SATEL / SIA-IP, Contact ID / SIA |
| Mottakernummer (R) |  |
| Linjeprefiks (L) |  |
| Meldingsformat | SIA-DCS / ADM-CID |
| Transport | TCP / UDP |
| Primærmottaker, adresse og port |  |
| Reservemottaker, adresse og port |  |
| Kryptering og nøkkellengde | AES-128 / AES-192 / AES-256 |
| Nøkkel overlevert hvordan | Ikke på e-post i klartekst |
| Heartbeat-intervall | sekunder |
| Tid før sentralen melder linjebrudd | minutter |
| Testrapport | hver \_\_\_ time |
| Utgående IP-adresse hos kunden |  |
| Kontaktperson hos sentralen |  |

## 4. Hendelsesliste

Alle koder som kan sendes, står i tabellene «Hva som sendes automatisk» i [Bruk](04-bruk.md) og «Soner og sonetyper» i [Konfigurasjon](03-konfigurasjon.md). Legg dem ved, og merk av hvilke soner som bruker egendefinerte koder.

## 5. Soneliste (mal)

| Sone | Type | Plassering | Detektor | Sensor i Home Assistant | Merknad |
| --- | --- | --- | --- | --- | --- |
| 1 | Innbrudd |  |  |  |  |
| 2 | Innbrudd |  |  |  |  |
| 10 | Brann |  |  |  |  |
| 11 | Vannlekkasje |  |  |  |  |
| 20 | Sabotasje |  |  |  |  |
| 30 | Strømbrudd |  |  |  |  |

Sonenumrene må være de samme som i oppsettet under **Konfigurer**. Oppgi også sone 0, som brukes når en innbruddsalarm ikke kan knyttes til en sone.

## 6. Brukerliste (mal)

| Brukernummer | Navn i Alarmo | Rolle | Kan koble fra |
| --- | --- | --- | --- |
| 0 | Ukjent bruker eller automasjon | – | – |
| 1 |  |  | Ja / nei |
| 2 |  |  | Ja / nei |

## 7. Kontaktpersoner og tiltaksinstruks (mal)

| Prioritet | Navn | Telefon | Rolle | Har nøkkel | Kodeord |
| --- | --- | --- | --- | --- | --- |
| 1 |  |  | Eier | Ja / nei | Avtales muntlig |
| 2 |  |  |  | Ja / nei |  |
| 3 |  |  |  | Ja / nei |  |

Sikkerhetsgruppen har egne vektere som rykker ut. Avtal derfor også adkomst og nøkler. Ta utgangspunkt i tiltaksinstruksen dere hadde for INTEGRA-anlegget.

| Hendelse | Tiltak fra sentralen |
| --- | --- |
| Innbrudd |  |
| Brann |  |
| Panikk / overfall |  |
| Vannlekkasje eller gass |  |
| Sabotasje eller sonefeil |  |
| Strømbrudd eller lavt batteri |  |
| Linjebrudd (heartbeat mangler) |  |
| Testrapport uteblir |  |

| Utrykning og adkomst | Avtale |
| --- | --- |
| Nøkkel til vekter | Deponert hos Sikkerhetsgruppen / nøkkelboks / ingen |
| Adkomst og alarmkode for vekter |  |
| Hvem som ringes før utrykning |  |
| Pris for utrykning og ved falsk alarm |  |
| Brannvesen ved brannalarm | Rekvireres direkte / etter verifisering |

Kodeordet bør ikke skrives i dokumenter som sendes på e-post. Avtal det direkte med sentralen.

## 8. Utstyrsliste og strømforsyning (mal)

| Utstyr | Modell og versjon | Plassering | Strøm | Batteritid |
| --- | --- | --- | --- | --- |
| Home Assistant | \[maskin\], Home Assistant \[versjon\] |  | UPS | timer |
| Integrasjon | `sia_dc09` 1.1.1 | – | – | – |
| Alarmpanel (programvare) | Alarmo \[versjon\] | – | – | – |
| Sonekort | Konnected Alarm Panel Pro, ESPHome \[versjon\] |  | UPS / eget batteri | timer |
| Ruter |  |  | UPS | timer |
| Reservenett | \[4G-ruter / ingen\] |  | UPS | timer |
| Sirene |  |  |  |  |
| Detektorer | Se sonelisten |  |  |  |

Oppgi den korteste batteritiden i kjeden. Det er så lenge anlegget kan sende alarmer uten strøm. FG-reglene krever minst 12 timer for grad 1 og 2.

## 9. Egenvurdering mot standardene

Anlegget oppfyller kravene til identifikasjon, overvåking og kryptering, men ikke kravene til sertifisering, dobbel overføringsvei eller vern mot utskifting av utstyr. Tabellen viser hvor det står.

| Krav | Nivå i standard eller regel | Løsningen | Vurdering |
| --- | --- | --- | --- |
| Tid før brudd i overføringen meldes | FG-200:3: 25 timer (grad 1), 30 minutter (grad 2), 180 sekunder (grad 3) | Heartbeat hvert \[90\] sekund. Sentralen bestemmer hvor raskt den melder brudd | Kan oppfylle grad 2 når sentralen melder brudd innen 30 minutter |
| Overføringstid | EN 50136-1: snitt 60 s (SP2) og 20 s (SP3) | Meldingen sendes med en gang den oppstår, og venter på ACK | Måles under igangkjøringstesten |
| Dobbel overføringsvei | FG-200:3 anbefaler alltid to veier over ulike medier | Én nettforbindelse. En reservemottaker er ikke en reservevei | Ikke oppfylt uten en 4G-ruter som reserve |
| Informasjonssikkerhet | EN 50136-1: påkrevd fra SP4 | AES-kryptering. Kvitteringer kontrolleres. Ingen meldingssignatur i DC-09 | Delvis. Ikke påkrevd for SP2 og SP3 |
| Vern mot utskifting av sender | EN 50136-1: påkrevd fra SP4 | Bare AES-nøkkelen identifiserer senderen | Ikke oppfylt. Ikke påkrevd for SP2 og SP3 |
| Strømforsyning | FG-200:3: minst 12 timer for grad 1 og 2 | Avhenger av UPS (se utstyrslisten) | Må dokumenteres |
| Overvåking av systemdeler | FG-200:3: forbindelser skal overvåkes | Tap av forbindelse til Konnected og sensorer meldes som sonefeil | Oppfylt for tap av forbindelse |
| Identifikasjon av objekt og alarmtype | FG-200:3: skal fremgå av overføringen | Objektnummer, hendelseskode, område og sone i hver melding | Oppfylt |
| Godkjent utstyr | FG-godkjent eller sertifisert etter EN 50131 | Ikke sertifisert | Ikke oppfylt |
| Installasjon og kontroll | FG-godkjent foretak og periodisk FG-kontroll | Installert og kontrollert av eier | Ikke oppfylt |

Tallene fra FG er hentet fra FG-200:3 (gyldig fra 1. september 2018), som FG nå lister blant eldre regler. Spør sentralen hvilken utgave de bruker. FGs egne regler sier også at forsikringsselskapene står fritt til å godta utstyr og foretak som ikke følger reglene.

## 10. Igangkjøringsprotokoll

Fyll ut under den felles testen med sentralen. Mål tiden fra hendelsen til den vises hos sentralen.

| Nr. | Test | Forventet hos sentralen | Kode mottatt | Tid (s) | OK |
| --- | --- | --- | --- | --- | --- |
| 1 | Heartbeat | NULL med riktig objektnummer |  |  |  |
| 2 | Tilkobling borte | CL / 3401 med bruker |  |  |  |
| 3 | Tilkobling hjemme | NL / 3441 med bruker |  |  |  |
| 4 | Frakobling | OP / 1401 med bruker |  |  |  |
| 5 | Innbrudd etter inngangsforsinkelse | BA / 1130 med riktig sone |  |  |  |
| 6 | Frakobling under alarm | BC / 1406, BH / 3130 og OP / 1401 |  |  |  |
| 7 | Brann | FA / 1110 og FH / 3110 |  |  |  |
| 8 | Vannlekkasje | WA / 1154 og WH / 3154 |  |  |  |
| 9 | Panikk | PA / 1120 |  |  |  |
| 10 | Sabotasje | TA / 1137 og TR / 3137 |  |  |  |
| 11 | Konnected-kortet koblet fra | Sonefeil for hver sone |  |  |  |
| 12 | Testrapport | RP / 1602 |  |  |  |
| 13 | Nettverkskabel trukket ut | Linjebrudd meldt innen avtalt tid |  |  |  |
| 14 | Kabel satt i igjen | Hendelsene i køen kommer fram i riktig rekkefølge |  |  |  |
| 15 | Primærmottaker stengt | Meldinger kommer via reservemottakeren |  |  |  |
| 16 | Strømbrudd | Strømbrudd meldt. Anlegget sender videre på batteri |  |  |  |

|  | Eier | Alarmsentral |
| --- | --- | --- |
| Navn |  |  |
| Dato |  |  |
| Signatur |  |  |

## 11. Driftsansvar og personvern

| Område | Ansvarlig | Avtale |
| --- | --- | --- |
| Anlegget, programvare og oppdateringer | Eier | Varsle sentralen før oppdatering og omstart |
| Feilretting ved linjebrudd eller sonefeil | Eier | Innen \[antall\] timer etter varsel |
| Endring av soner, brukere eller kontaktpersoner | Eier | Sendes skriftlig til sentralen |
| Bytte av AES-nøkkel | Eier og sentral | Avtales og testes samtidig |
| Periodisk test | Eier og sentral | Hver \[måned / halvår\] |
| Mottak og oppfølging av alarmer | Sentral | I henhold til tiltaksinstruksen |

Sentralen får navn og telefonnummer til kontaktpersonene, adressen, brukernavn med nummer og alle hendelser fra anlegget. Sentralen er behandlingsansvarlig for opplysningene den lagrer, og bør opplyse om hvordan de lagres og slettes. Kontaktpersonene bør vite at de er oppført.

## Kilder

- [FG-200:3 FG-regler for automatiske innbrudds- og overfallsalarmsystemer (2018)](https://www.fgsikring.no/siteassets/regler/innbrudd/innbruddsalarmserien/gamle-regler/fg-200_3-innbruddsalarmregler.pdf)
- [FG-201:1 Sertifisering og FG-godkjenning av foretak](https://www.fgsikring.no/siteassets/regler/innbrudd/innbruddsalarmserien/gamle-regler/fg-201_1-fg-regler-for-sertifisering-av-ias-foretak.pdf)
- [EN 50136-1 Alarm transmission systems, tabeller for ATS-kategorier (utdrag)](https://dnaop.com/html/62154_2.html)
- [EN 50136-1, krav til tilgjengelighet og sikkerhet (utdrag)](https://dnaop.com/html/62154_3.html)
- [Sikkerhetsgruppen AS: egen FG-godkjent, døgnbemannet alarmsentral med utrykning](https://sikkerhetsgruppen.no/sikkerhet-naeringsbygg-ostlandet)
- [Satel INTEGRA programmeringsmanual (innstillinger for SIA-IP)](https://www.riel.hu/media/integra128plusprogramozasiramozasieng-60cb7dd0ea7c1.pdf)
- [Home Assistant: integrasjonen Satel Integra](https://www.home-assistant.io/integrations/satel_integra/)
