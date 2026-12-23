# Endringslogg

| Versjon | Dato | Endringer |
| --- | --- | --- |
| 1.4.1 | 23.12.2026 | Retting: når en brannsone eller annen døgnsone utløser Alarmo, sendes ikke lenger innbrudd (BA), «alarm avbrutt» (BC) eller «frakoblet» (OP). Det gjelder både til vanlig og under gangtest. Gangtesten avsluttes bare når alarmen kobles til, ikke når Alarmo utløses av en sone i testen. 2 nye tester |
| 1.4.0 | 23.12.2026 | Gangtest kan sende vanlige alarmkoder (BA/BH, FA/FH og så videre), slik mange alarmsentraler forventer når objektet er satt i test. Dette er nå standard. Valget «Koder ved gangtest» ligger under Alarmpanel og brukere, og tjenesten `walk_test_start` har feltet `codes`. En sone som fortsatt er utløst når testen slutter, får gjenoppretting før TE. 1 ny test |
| 1.3.1 | 23.12.2026 | Retting: «Start gangtest» mens en test pågår, starter ikke lenger testen på nytt. Før ble resultatene nullstilt og TS sendt på nytt for hvert trykk. Nå får du beskjed om å stoppe testen først |
| 1.3.0 | 23.12.2026 | Gangtest som i SATEL INTEGRA: knappene «Start gangtest» og «Stopp gangtest», tjenestene `walk_test_start` og `walk_test_stop` og entiteten «Gangtest». Valgte soner sender testkoder (BX/FX/GX/TX, CID 611–615) i stedet for alarm, med TS/TE (CID 607) ved start og slutt. Bare når alarmen er frakoblet, maks 50 minutter, og tilkobling avslutter testen. Varsel med resultat. Testmottaket kjenner de nye kodene. 3 nye tester |
| 1.2.4 | 21.12.2026 | Sonelisten i Konfigurer-menyen og under «Endre eller slett sone» viser navnet på sensoren og sonetypen med vanlig tekst, for eksempel «Sone 1: Inngangsdør – Innbrudd – inngang/utgang (forsinket)». 1 ny test |
| 1.2.3 | 21.12.2026 | «Aktiv mottaker» viser adressen som svarte, og adressene til primær- og reservemottaker. «Siste kvittering» viser adressen som kvitterte. Loggen viser mottakerne ved oppstart. 1 ny test |
| 1.2.2 | 17.12.2026 | Retting: ved omstart av Home Assistant sendes ikke lenger «feil borte» (BJ/FJ/UJ) for alle soner. Gjenoppretting sendes bare for soner der en feil faktisk er meldt, og det huskes over omstart. 1 ny test |
| 1.2.1 | 17.12.2026 | Feilsøking av brukernummer: advarsel i loggen når Alarmo oppgir et ukjent navn eller ingen bruker. Entiteten «Siste hendelse» viser navnet fra alarmpanelet og brukernummeret som ble sendt, og hendelsesteksten viser brukernummeret. Diagnostikken viser kjente brukere. 1 ny test |
| 1.2.0 | 17.12.2026 | Sonetyper som i SATEL INTEGRA: innbrudd inngang/utgang (134), innvendig (132), skallsikring (131), dag/natt (135) og 24 t (133), brann røyk (111) og varme (114), panikk hørbar (123) og stille (122). Innbrudd via panelet bruker nå koden for sonetypen, og egen Contact ID-kode på en innbruddssone blir brukt. Panikk sender nå 123 i stedet for 120. 1 ny test |
| 1.1.3 | 17.12.2026 | Retting: valg av sone under «Endre eller slett sone» er nå en liste med radioknapper som alltid kan velges. Menyteksten forklarer hvor soner endres. 2 nye tester |
| 1.1.2 | 17.12.2026 | Eget ikon i Home Assistant og HACS (mappen `brand/`). Krever Home Assistant 2026.3 eller nyere for å vises |
| 1.1.1 | 14.12.2026 | Sikkerhet: med kryptering på godtas bare kryptert ACK med riktig sekvensnummer og objektnummer og tidsstempel innenfor 120 sekunder. DUH sletter ikke lenger hendelser. Klar for GitHub og HACS. 6 nye tester |
| 1.1.0 | 14.12.2026 | Oppsett i grensesnittet med tilkoblingstest og Konfigurer-meny for tilkobling, tider, alarmpanel, brukere og soner. Egen enhet med statusentiteter og knapper for testrapport og heartbeat. Diagnostikk. Norsk og engelsk tekst. YAML-oppsett hentes inn automatisk |
| 1.0.0 | 14.12.2026 | Første versjon: SIA DC-09 over TCP og UDP, SIA-DCS og ADM-CID, AES, reservemottaker, lagret kø, heartbeat, testrapport, alarmpanel og døgnsoner. Oppsett i YAML |

## Planlagt

Disse forbedringene er foreslått etter sammenligningen med SATEL VERSA Plus LTE:

- Begrensning på gjentatte hendelser fra samme sensor
- Testrapport på fast klokkeslett
- Valg for MAC-adresse og tidsstempel i meldingene
- Gjenoppretting først etter sirene eller frakobling
- Navn på sone og område i SIA-meldinger
- Flere objektnumre per anlegg
