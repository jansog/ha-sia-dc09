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
| Brann eller annen alarm sendes ved oppstart | Sensoren står som aktiv (på) i Home Assistant, ofte fordi detektoren er koblet som normalt lukket | Se tilstanden til sensoren under Innstillinger → Enheter og tjenester. Viser den at noe er oppdaget uten at det er tilfellet, slå på **Inverter** på sonen |
| Entitetene har fortsatt gammel IP-adresse i navnet etter bytte av mottaker | Home Assistant endrer ikke entitets-ID-er når oppsettet endres | Se attributtene **Adresse som svarte** og **Primærmottaker** på **Aktiv mottaker**. Vil du ha nye ID-er, gi enheten nytt navn under **Innstillinger → Enheter** og velg å endre entitets-ID-ene |
| Til- og frakobling sendes med bruker 0 | Navnet fra Alarmo står ikke i brukerlisten, eller Alarmo oppgir ingen bruker fordi det ble koblet til eller fra uten kode | Se attributtet **Bruker fra alarmpanelet** på entiteten **Siste hendelse** og advarselen i loggen. Legg inn akkurat det navnet under **Alarmpanel og brukere**, for eksempel `Jan=1`. Er feltet tomt, slå på kode for til- og frakobling i Alarmo |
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

## Testmottaket

Repoet har et testmottak med nettside, [SIA DC-09 testmottak](../sia_dc09_testmottak/DOCS.md). Det tar imot meldingene, viser dem tolket, og lar deg velge hvordan mottaket svarer: vanlig kvittering, ingen svar, forsinket svar, NAK, DUH eller falske kvitteringer. Det melder også linjebrudd når meldingene stopper.

![Nettsiden til testmottaket](images/testmottak.png)

- **I Home Assistant:** Legg til `https://github.com/jansog/ha-sia-dc09` under **Innstillinger → Apper → App-butikk → Repositorier**, og installer **SIA DC-09 testmottak**.
- **På en PC:** `pip install cryptography`, og deretter `python3 sia_dc09_testmottak/testmottak.py --account 1234:<nøkkel>`. Åpne `http://localhost:8099`.

Sett mottakerserveren i integrasjonen til adressen der testmottaket kjører, og port 12000. Husk å sette tilbake alarmsentralens adresse etterpå.

Det enkle kommandolinjeprogrammet `tools/test_receiver.py` finnes fortsatt, for den som bare vil se meldingene i en terminal.
