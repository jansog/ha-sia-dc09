# Feilsøking

Begynn med sensoren **Siste feil**. Feilmeldingene er på engelsk og starter med hvilken mottaker det gjelder, `primary` eller `backup`.

## Symptomer, årsaker og tiltak

| Symptom eller melding | Sannsynlig årsak | Tiltak |
| --- | --- | --- |
| SIA DC-09 finnes ikke under Legg til integrasjon | Mappen ligger feil, eller Home Assistant er ikke startet på nytt | Sjekk at `/config/custom_components/sia_dc09/manifest.json` finnes, start på nytt og tøm hurtigbufferen i nettleseren |
| «Fikk ikke kvittering fra alarmsentralen» i oppsettet | Feil adresse eller port, brannmur, eller sentralen kjenner ikke objektnummeret | Sjekk opplysningene med sentralen. Lagre uten tilkoblingstest og prøv testmottakeren |
| `TimeoutError` | Ingen svar innen ventetiden | Sjekk adresse, port, TCP/UDP og brannmur. Øk ventetiden ved treg forbindelse |
| `ConnectionRefusedError` | Mottakeren lytter ikke på porten | Sjekk port og TCP/UDP med sentralen |
| `CRC mismatch` eller `length mismatch` | Svaret ble ødelagt, eller mottakeren følger ikke DC-09 | Sjekk med sentralen at porten er for DC-09 |
| `could not decrypt block (wrong key?)` | Feil AES-nøkkel eller nøkkelformat | Sjekk nøkkelen og om den er tekst eller hex |
| `received encrypted frame but no key configured` | Sentralen krypterer, men du har ingen nøkkel | Legg inn AES-nøkkelen |
| `unencrypted ACK while encryption is enabled` | Sentralen kvitterer ukryptert, eller noen forfalsker svar | Spør sentralen om de krypterer kvitteringer. Ikke slå av kryptering for å omgå feilen |
| `wrong account` | Kvitteringen har et annet objektnummer | Sjekk objektnummeret med sentralen |
| `possible replay or wrong clock` | Klokken i Home Assistant eller hos sentralen går feil | Sjekk tiden i Home Assistant og be sentralen sjekke sin |
| `NAK - receiver rejected timestamp` | Klokken i Home Assistant går feil | Slå på NTP i vertssystemet og start på nytt |
| `DUH - receiver does not understand` | Feil meldingsformat, objektnummer, prefiks eller kryptering | Sjekk alle feltene under Tilkobling med sentralen |
| Forbindelse er av, men køen er 0 | Bare heartbeat feiler | Samme tiltak som over. Ingen alarmhendelser venter |
| Til- og frakobling sendes med bruker 0 | Brukernavnet er ukjent | Sjekk at navnet under Alarmpanel og brukere er likt Alarmo |
| Innbrudd sendes med sone 0 | Sensoren er ikke lagt til som sone | Legg den til som innbruddssone |
| Døgnsone sender ingenting | Feil type, eller invertering står feil | Sjekk sonetypen og Inverter |

## Logging

Slå på feilsøkingslogging i `configuration.yaml` og start Home Assistant på nytt:

```yaml
logger:
  logs:
    custom_components.sia_dc09: debug
```

Loggen under **Innstillinger → System → Logger** viser da hver ramme som sendes (`TX`) og mottas (`RX`). Med kryptering vises innholdet som hex. Slå loggingen av igjen når du er ferdig.

## Diagnostikk

Gå til **Innstillinger → Enheter og tjenester → SIA DC-09**, trykk på de tre prikkene og velg **Last ned diagnostikk**. Filen inneholder innstillingene, status og køen. AES-nøkkelen er fjernet, men filen kan inneholde brukernavn og IP-adresser. Se gjennom den før du deler den.

## Testmottakeren

Repoet har en enkel DC-09-mottaker i `tools/test_receiver.py`. Den viser alle meldinger og svarer med ACK, eller med NAK når klokken går feil.

1. Installer Python 3 på en PC i samme nett, og kjør `pip install cryptography`.
2. Start mottakeren med samme nøkkel som i oppsettet: `python3 tools/test_receiver.py --port 12000 --key <nøkkel>`. Legg til `--key-format hex` for en hex-nøkkel.
3. Legg inn PC-ens IP-adresse som mottakerserver i Home Assistant.
4. Koble Alarmo til og fra, og se at meldingene vises i terminalen.
5. Sett tilbake sentralens adresse når du er ferdig.

Mottakeren lytter på alle nettverkskort, både TCP og UDP. Bruk den bare til testing.
