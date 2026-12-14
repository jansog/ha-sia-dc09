# Sikkerhet og drift

Den største risikoen er at en alarm ikke kommer fram. Det kan skyldes strøm, nett eller angrep. Heartbeat, kø og kryptering reduserer risikoen, men fjerner den ikke.

## Trusler, tiltak og restrisiko

| Trussel | Tiltak i integrasjonen | Restrisiko og hva du kan gjøre |
| --- | --- | --- |
| Strøm- eller nettbrudd hos Home Assistant | Heartbeat avslører bruddet hos sentralen. Køen sendes når forbindelsen er tilbake | Alarmer under bruddet kommer for sent. Bruk UPS og en 4G-ruter som reserve |
| Avlytting av meldinger | AES-kryptering | Uten kryptering kan alle på veien lese meldingene. Slå alltid på kryptering |
| Falske kvitteringer som skjuler at alarmen ikke kom fram | Krever kryptert ACK med riktig sekvensnummer, objektnummer og ferskt tidsstempel | Den som har nøkkelen, kan lage gyldige kvitteringer. Beskytt nøkkelen |
| Falske DUH- eller NAK-svar | Fører aldri til at en hendelse slettes | Kan forsinke levering. Sentralen ser at heartbeat stopper |
| Blokkering av trafikken | Varsel i Home Assistant og hos sentralen | Kan ikke hindres med programvare. Bruk en reserveforbindelse |
| Tyveri av AES-nøkkelen | Fjernet fra diagnostikk | Ligger i klartekst i konfigurasjonen og i sikkerhetskopier. Begrens tilgangen og krypter sikkerhetskopiene |
| Misbruk av Home Assistant-kontoer | Bare administratorer kan endre oppsettet | Alle brukere kan sende hendelser via tjenestene. Gi bare nødvendige personer tilgang |
| Endret kode ved oppdatering | Koden ligger åpent på GitHub | Les endringene før du oppdaterer, og oppdater bare fra ditt eget repo |
| Feil i koden | 20 automatiske tester og test mot pysiaalarm | Ikke gjennomgått av noen uavhengig. Test grundig med sentralen |

## Anbefalt sikkerhetsoppsett

- Bruk kryptering med en nøkkel på 32 byte (AES-256) hvis sentralen støtter det, ellers 16 byte.
- Bruk sterke passord og tofaktorinnlogging på Home Assistant. Gi færrest mulig administratortilgang.
- Ikke gjør Home Assistant tilgjengelig fra internett uten en sikker løsning, som Home Assistant Cloud eller VPN.
- Krypter sikkerhetskopiene, og lagre dem et sikkert sted.
- Sett heartbeat-intervallet så kort som sentralen godtar.
- Lag automasjonen som varsler på mobilen når forbindelsen er nede (se [Bruk](04-bruk.md)).
- Ikke la testmottakeren i `tools/` stå på i drift.

## Drift

| Område | Krav eller anbefaling |
| --- | --- |
| Klokke | Home Assistant må ha riktig tid via NTP. Mottakere avviser som regel tidsstempler som avviker mer enn +20 / −40 sekunder. Kvitteringer må ligge innenfor 120 sekunder |
| Strøm | UPS på Home Assistant, Konnected, ruter og eventuell 4G-ruter. Hold oversikt over hvor lenge batteriet varer |
| Nett | En 4G-ruter som tar over automatisk når fastlinjen faller ut |
| Sikkerhetskopi | Ta jevnlige sikkerhetskopier. Integrasjonen, nøkkelen og køen er med |
| Overvåking | Se jevnlig at Forbindelse står som tilkoblet, og at Hendelser i kø er 0 |
| Logg | Slå bare på feilsøkingslogging mens du feilsøker. Den viser alle meldinger |

## Godkjenning og forsikring

Mange norske alarmsentraler og forsikringsselskaper krever alarmanlegg godkjent av Forsikringsgiverne (FG). Home Assistant, Konnected og denne integrasjonen er ikke FG-godkjent.

- Spør alarmsentralen om de tar imot DC-09 fra utstyr som ikke er godkjent, og på hvilke vilkår.
- Spør forsikringsselskapet om anlegget gir rabatt, eller om det påvirker kravene i forsikringen.
- Få svarene skriftlig.

## Sjekkliste for test med alarmsentralen

Avtal en testperiode med sentralen, slik at de ikke rykker ut. Kryss av etter hvert.

- [ ] Test først mot testmottakeren (se [Feilsøking](07-feilsoking.md))
- [ ] Oppsettet er lagret med **Test forbindelsen** på
- [ ] Sentralen ser heartbeat med riktig objektnummer
- [ ] Tilkobling borte og hjemme kommer fram med riktig bruker
- [ ] Frakobling kommer fram med riktig bruker
- [ ] Innbrudd kommer fram med riktig sone, etter inngangsforsinkelsen
- [ ] Avbrudd og gjenoppretting kommer fram når alarmen slås av
- [ ] Hver døgnsone er utløst og gjenopprettet minst én gang
- [ ] Sonefeil kommer fram når Konnected-kortet kobles fra
- [ ] Testrapporten kommer fram
- [ ] Sentralen melder linjebrudd når nettverkskabelen trekkes ut
- [ ] Hendelser i køen sendes når kabelen settes i igjen
- [ ] Reservemottakeren tar over når primærmottakeren er stengt
- [ ] Sentralen bekrefter at testen er godkjent

## Vedlikehold

- **Hver måned:** Sjekk at testrapportene kommer fram hos sentralen, og at køen er tom.
- **Hvert halvår:** Utløs en døgnsone og en innbruddsalarm i avtale med sentralen.
- **Ved oppdatering av Home Assistant:** Sjekk etterpå at Forbindelse står som tilkoblet.
- **Ved ny AES-nøkkel:** Endre den under Konfigurer → Tilkobling samtidig som sentralen bytter, og test med en gang.
- **Ved nye sensorer:** Legg dem til som soner, og gi sentralen sonelisten.
