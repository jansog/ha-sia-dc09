# Bruk

Ved vanlig bruk trenger du ikke gjøre noe. Integrasjonen følger med på alarmpanelet og sensorene og sender det sentralen skal ha.

## Hva som sendes automatisk

| Når dette skjer | SIA-DCS | ADM-CID |
| --- | --- | --- |
| Anlegget kobles til (borte, ferie, egendefinert) | CL + bruker | 3401 + bruker |
| Anlegget kobles til (hjemme, natt) | NL + bruker | 3441 + bruker |
| Anlegget kobles fra | OP + bruker | 1401 + bruker |
| Alarmen går (Alarmo utløst) | BA per sone som utløste | 1130 per sone |
| Utløst alarm avsluttes | BH per sone | 3130 per sone |
| Anlegget kobles fra mens alarmen går | BC + bruker, deretter OP | 1406 + bruker, deretter 1401 |
| En døgnsone utløses / blir normal | Se sonetypen | Se sonetypen |
| En sensor blir utilgjengelig / kommer tilbake | BT, FT eller UT / BJ, FJ eller UJ | 1380 eller 1373 / 3380 eller 3373 |
| Intervallet for testrapport er gått | RP | 1602 |
| Ingen annen melding er sendt på en stund | NULL | NULL |

Koder for hver sonetype står i [Konfigurasjon](03-konfigurasjon.md). Hendelser sendes én og én i den rekkefølgen de skjedde.

## Status og knapper

Hver alarmsentral får en egen enhet under **Innstillinger → Enheter og tjenester → SIA DC-09**.

| Entitet | Type | Viser eller gjør |
| --- | --- | --- |
| Forbindelse | Binær sensor | På når siste melding ble kvittert. Utilgjengelig til første forsøk er gjort |
| Hendelser i kø | Sensor | Antall hendelser som ikke er kvittert. Skal normalt være 0 |
| Siste hendelse | Sensor | Beskrivelse av siste kvitterte hendelse, med tidspunkt som attributt |
| Siste kvittering | Sensor | Tidspunkt for siste ACK, også for heartbeat |
| Aktiv mottaker | Sensor (diagnostikk) | Primær eller reserve |
| Siste feil | Sensor (diagnostikk) | Feilmeldingen fra siste mislykkede forsøk |
| Send testrapport | Knapp | Legger RP / CID 602 i køen |
| Send heartbeat nå | Knapp (diagnostikk) | Sender NULL så snart køen er tom |

## Gangtest

Gangtesten virker som «Test av soner» i SATEL INTEGRA. Du går rundt og utløser hver sone, og alarmsentralen får en testmelding for hver sone i stedet for en alarm. Alarmo utløses ikke, siden alarmen er frakoblet, så sirenen går ikke.

1. Koble fra alarmen. Gangtest kan ikke startes når alarmen er på.
2. Trykk **Start gangtest** på enheten for alarmsentralen. Testen varer i 30 minutter. Med tjenesten `sia_dc09.walk_test_start` kan du velge 1–50 minutter og bestemte soner.
3. Gå forbi hver bevegelsesføler, åpne hver dør og test røykvarslerne med testknappen.
4. Trykk **Stopp gangtest**, eller vent til tiden er ute. Tilkobling av alarmen avslutter også testen.
5. Et varsel i Home Assistant viser hvilke soner som ble testet og hvilke som mangler. Det samme står på entiteten **Gangtest**.

| Hendelse | SIA | Contact ID |
| --- | --- | --- |
| Gangtest startet | `TS` | `1607` |
| Innbruddssone testet | `BX` | `1613` |
| Brannsone testet | `FX` | `1614` |
| Panikksone testet | `TX` | `1615` |
| Gassone testet | `GX` | `1611` |
| Annen sone testet | `TX` | `1611` |
| Gangtest avsluttet | `TE` | `3607` |

Hver sone meldes én gang per test. Soner som ikke er med i testen, virker som vanlig. Feil på soner (utilgjengelig) meldes som vanlig også under testen.

Røykvarslerne har egen sirene, som piper når du trykker på testknappen. Den kan ikke slås av fra Home Assistant. Gi beskjed til alarmsentralen før du starter, slik at de vet at testmeldingene kommer.

## Varsler

Når en melding ikke kommer fram, vises varselet **SIA DC-09: forbindelse brutt** i Home Assistant, med årsaken. Hendelsene blir liggende i køen og sendes når forbindelsen er tilbake. Da forsvinner varselet av seg selv.

Varselet når bare den som åpner Home Assistant. Lag en automasjon som sender varsel til mobilen (se under).

## Tjenester

Tjenestene kan brukes i automasjoner, skript og knapper i dashbordet.

**`sia_dc09.send_event`** legger en hendelse i køen.

| Felt | Påkrevd | Verdier | Forklaring |
| --- | --- | --- | --- |
| `sia_code` | Ved SIA-DCS | To bokstaver | For eksempel PA for panikk |
| `cid_event` | Ved ADM-CID | 0–999 | For eksempel 120 for panikk |
| `cid_qualifier` | Nei | 1, 3 eller 6 | 1 = ny hendelse, 3 = gjenoppretting, 6 = tidligere rapportert. Standard 1 |
| `zone` | Nei | 0–999 | Sone eller bruker. Standard 0 |
| `partition` | Nei | 0–99 | Standard er området i innstillingene |
| `description` | Nei | Tekst | Vises bare i Home Assistant |
| `config_entry_id` | Ved flere sentraler | Integrasjonen | Hvilken alarmsentral hendelsen skal til |

Oppgi gjerne både `sia_code` og `cid_event`. Da virker automasjonen selv om meldingsformatet endres senere.

**`sia_dc09.send_test`** sender en testrapport. Feltet `config_entry_id` trengs bare ved flere alarmsentraler.

## Automasjoner

Entitets-ID-ene i eksemplene følger navnet på enheten og språket i Home Assistant. Slå opp de riktige under enheten, og bytt dem ut.

**Panikkknapp** fra en fjernkontroll eller knapp i dashbordet:

```yaml
automation:
  - alias: Panikk til alarmsentral
    triggers:
      - trigger: state
        entity_id: input_button.panikk
    actions:
      - action: sia_dc09.send_event
        data:
          sia_code: PA
          cid_event: 120
          zone: 99
          description: Panikk fra dashbord
```

**Varsel på mobilen** når forbindelsen har vært nede i 5 minutter:

```yaml
automation:
  - alias: Alarmsentral nede
    triggers:
      - trigger: state
        entity_id: binary_sensor.alarmsentral_1234_forbindelse
        to: "off"
        for: "00:05:00"
    actions:
      - action: notify.mobile_app_telefon
        data:
          title: Alarmsentral nede
          message: "{{ states('sensor.alarmsentral_1234_siste_feil') }}"
```

**Varsel når hendelser blir liggende** i køen i mer enn 10 minutter:

```yaml
automation:
  - alias: Alarmhendelser i kø
    triggers:
      - trigger: numeric_state
        entity_id: sensor.alarmsentral_1234_hendelser_i_ko
        above: 0
        for: "00:10:00"
    actions:
      - action: notify.mobile_app_telefon
        data:
          message: "{{ trigger.to_state.state }} alarmhendelser venter på å bli sendt"
```

## Dashbord

Den enkleste måten er å åpne enheten under **Enheter og tjenester** og velge **Legg til i dashbord**. Du kan også lage et kort selv:

```yaml
type: entities
title: Alarmsentral
entities:
  - entity: binary_sensor.alarmsentral_1234_forbindelse
  - entity: sensor.alarmsentral_1234_siste_hendelse
  - entity: sensor.alarmsentral_1234_siste_kvittering
  - entity: sensor.alarmsentral_1234_hendelser_i_ko
  - entity: button.alarmsentral_1234_send_testrapport
```
