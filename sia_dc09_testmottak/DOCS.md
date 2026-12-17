# SIA DC-09 testmottak

Testmottaket tar imot alarmmeldinger med SIA DC-09, slik en alarmsentral gjør, og viser hver melding på en nettside i Home Assistant. Du velger selv hvordan mottaket svarer. Da kan du teste at alarmen kvitteres, at meldinger sendes på nytt, og at senderen avviser falske kvitteringer, før du kobler til den ekte alarmsentralen.

Meldingene tolkes med egen kode, ikke med koden i integrasjonen SIA DC-09. Da avsløres feil som ellers ville gått likt begge veier.

![Nettsiden til testmottaket](https://raw.githubusercontent.com/jansog/ha-sia-dc09/main/docs/images/testmottak.png)

## Installasjon

1. Gå til **Innstillinger → Apper → App-butikk** (i eldre versjoner: **Tillegg → Tilleggsbutikk**).
2. Trykk på de tre prikkene øverst til høyre og velg **Repositorier**.
3. Legg til `https://github.com/jansog/ha-sia-dc09` og lukk vinduet.
4. Finn **SIA DC-09 testmottak**, og trykk **Installer**.
5. Gå til fanen **Konfigurasjon**, legg inn kontoene (se under) og trykk **Lagre**.
6. Trykk **Start**. Slå på **Vis i sidepanelet** hvis du vil ha snarvei.

## Konfigurasjon

| Innstilling | Forklaring |
| --- | --- |
| Kontoer | Objektnummeret (3–16 hex-tegn), AES-nøkkelen og om nøkkelen er tekst (`ascii`) eller `hex`. Nøkkelen må være lik den i integrasjonen. Tom nøkkel betyr ukryptert. Meldinger fra kontoer som ikke står her, besvares med DUH |
| Linjebrudd etter | Sekunder uten meldinger før mottaket melder linjebrudd. Sett den litt over heartbeat-intervallet i integrasjonen. 0 slår det av |
| Største tidsavvik fremover og bakover | Meldinger med tidsstempel utenfor grensene besvares med NAK, som hos en ekte alarmsentral. Standard er +20 og −40 sekunder |

```yaml
accounts:
  - account: "1234"
    key: "0123456789ABCDEF"
    key_format: ascii
supervision_timeout: 300
max_skew_future: 20
max_skew_past: 40
```

Mottaket lytter på port 12000 med både TCP og UDP. Du kan endre porten under **Nettverk**.

## Koble integrasjonen til testmottaket

Gå til **Innstillinger → Enheter og tjenester → SIA DC-09 → Konfigurer → Tilkobling**:

| Felt | Verdi |
| --- | --- |
| Mottakerserver | IP-adressen til Home Assistant, for eksempel `192.168.1.10` |
| Port | `12000`, eller porten du valgte under Nettverk |
| Objektnummer, AES-nøkkel og nøkkelformat | Det samme som i testmottaket |

Lagre og lukk. Linjetesten (NULL) skal da dukke opp i testmottaket med en gang.

Husk å sette tilbake alarmsentralens adresse når du er ferdig.

## Bruk

Åpne testmottaket fra sidepanelet eller med **Åpne nettsiden**. Siden oppdateres hvert annet sekund og viser:

- **Kontoer og linje:** om hver konto har sendt nylig, eller om det er linjebrudd.
- **Svar fra mottaket:** hvordan mottaket svarer på neste melding.
- **Mottatte meldinger:** tid, konto, type, sekvensnummer, kode, hendelse, område, sone eller bruker, om meldingen var kryptert, hvor mye klokken avviker, hva mottaket svarte, og status.

Alt lagres også i `hendelser.csv`, som du laster ned fra nettsiden.

### Svarmoduser og hva du skal se

| Svarmodus | Hva du skal se i Home Assistant |
| --- | --- |
| Normal kvittering (ACK) | Forbindelse er på, og Hendelser i kø er 0 |
| Ikke svar | Nye forsøk og bytte til reservemottaker. Hendelser i kø øker, og varselet om brudd vises |
| Forsinket ACK | Med forsinkelse over ventetiden i integrasjonen: nye forsøk med samme sekvensnummer |
| Svar med NAK | Nye forsøk med nytt tidsstempel. Siste feil nevner NAK |
| Svar med DUH | Meldingen blir liggende i køen, og Siste feil nevner DUH |
| Ukryptert ACK på kryptert melding | Kvitteringen avvises. Siste feil: `unencrypted ACK while encryption is enabled` |
| ACK med feil sekvensnummer | Kvitteringen avvises. Siste feil: `wrong sequence` |
| ACK med gammelt tidsstempel | Kvitteringen avvises. Siste feil: `possible replay or wrong clock` |

Sett modusen tilbake til **Normal kvittering**. Da skal alt som lå i køen, komme fram i riktig rekkefølge.

### Forslag til testrunde

1. Normal kvittering: koble Alarmo til og fra, og utløs en alarm. Sjekk koder, soner og brukernumre.
2. Utløs hver døgnsone og se at alarm og gjenoppretting kommer fram.
3. Koble fra Konnected-kortet og se at sonefeil kommer fram.
4. Velg **Ikke svar**, utløs en alarm og vent et par minutter. Bytt tilbake og se at hendelsen kommer fram.
5. Prøv de tre feilkvitteringene og se at integrasjonen avviser dem.
6. Stopp testmottaket og se at det ikke kommer svar. Start det igjen og se linjen bli OK.

## Kjøre testmottaket på en PC

Programmet kan også kjøres uten Home Assistant:

```bash
pip install cryptography
python3 testmottak.py --account 1234:0123456789ABCDEF
```

Åpne `http://localhost:8099`. Flere kontoer legges til med flere `--account`. Bruk `--account 1234:<nøkkel>:hex` for en hex-nøkkel, og `--help` for alle valg. På en PC er nettsiden ikke beskyttet med passord, så bruk den bare i et nett du stoler på.

## Sikkerhet

- Nettsiden er bare tilgjengelig gjennom Home Assistant.
- Port 12000 er åpen i lokalnettet så lenge testmottaket kjører. Stopp det når du er ferdig, og ikke åpne porten mot internett.
- Testmottaket starter ikke av seg selv når Home Assistant starter.
- Det er et testverktøy. Det varsler ingen og erstatter ikke en alarmsentral.
