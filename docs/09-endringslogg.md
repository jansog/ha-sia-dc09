# Endringslogg

| Versjon | Dato | Endringer |
| --- | --- | --- |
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
