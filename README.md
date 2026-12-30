# Wat verandert er in een Nederlands stroomsysteem met een CO₂-limiet als er 1 GW kernenergie bijkomt?

## Uitvoeren

Vereist Python 3.12 of nieuwer. Meerdere vastgezette dependencies vereisen Python 3.12.

Installeer eerst Python 3.12 als die nog niet op je computer staat, bijvoorbeeld met het macOS-installatiepakket van [python.org](https://www.python.org/downloads/macos/). Controleer in een terminal dat het commando `python3.12 --version` een versie `3.12.x` toont.

Gebruik je de standaard macOS-installatie van python.org, voer dan eenmalig dit commando uit in Terminal. Het configureert de certificaten die Python nodig heeft voor HTTPS-downloads:

```bash
"/Applications/Python 3.12/Install Certificates.command"
```

Een virtual environment installeert Python niet zelf: `python3.12 -m venv` maakt een
omgeving met de interpreter die al op je computer is geïnstalleerd. Gebruik daarom hieronder expliciet `python3.12`. De bestaande `.venv` kan een oudere Python-versie bevatten; deze instructies maken een aparte `.venv312`.

```bash
python3.12 -m venv .venv312
source .venv312/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python data.py && python run.py && python sensitivity.py
```

Controleer na het activeren van de omgeving ook dat `python --version` Python 3.12.x toont.

`data.py` downloadt de OPSD-uurdata, selecteert 2017 en schrijft `data/nl_2017.csv`. Onvolledige uren worden niet ingevuld, maar weggelaten. `run.py` gebruikt die profielen met PyPSA en HiGHS en schrijft de resultaten naar `results/`.

## Scenario's en figuren

- **A:** CO₂-limiet van 20 miljoen ton, geen kernenergie.
- **B:** dezelfde CO₂-limiet, maximaal 1 GW kernenergie beschikbaar.
- **C:** als B, met 50% hogere gasprijs.

Het model kiest zelf de capaciteit van zon, wind op land, wind op zee, gas en kernenergie; in B en C is 1 GW kernenergie een bovengrens, geen verplichte investering. De runner maakt `results/capacity_mix.png` (capaciteitsmix) en `results/system_costs.png` (totale jaarlijkse systeemkosten). CSV-bestanden met capaciteiten, kosten en uurdispatch worden ook opgeslagen.

### Gevoeligheidsanalyse

Voer na `python data.py` en `python run.py` ook `python sensitivity.py` uit. De analyse rekent de volledige uurlijkse optimalisatie door en schrijft `results/nuclear_sensitivity.png` en `results/nuclear_sensitivity.csv`.

- De eerste lijn varieert de kosten van kernenergie bij de ingestelde CO₂-limiet. De verlaging wordt toegepast op investering, vaste O&M, variabele kosten en brandstofkosten.
- De tweede lijn varieert de CO₂-limiet van 50% tot 150% van de ingestelde waarde, bij de huidige kernenergiekosten. Naast het gekozen kernenergievermogen toont die de schaduwprijs van CO₂.
- De schaduwprijs is `-mu` van de CO₂-beperking in het optimalisatiemodel, uitgedrukt in €/ton. Het is de verandering in modelkosten bij ongeveer één ton extra toegestane uitstoot, geen marktprijs of belastingtarief.
- Een punt telt als kernenergie gekozen wanneer het model meer dan 1 MW installeert. De sweep is een raster van gevoeligheidspunten; omslagwaarden liggen dus tussen geteste punten.

**Uitkomst met de huidige invoer:** bij een CO₂-limiet van 20 Mt kiest het model 1 GW kernenergie zodra de vier kernenergiekosten samen 27,5% lager zijn; bij 25% lager kiest het nog 0 MW. Bij de huidige kernenergiekosten kiest het model 209 MW bij 12,5 Mt, maar 0 MW bij 13,125 Mt: de omslag ligt dus tussen ongeveer 12,5 en 13,1 Mt. De CO₂-schaduwprijs is circa €139/ton bij 20 Mt en €370/ton bij 12,5 Mt. Dit zijn modeluitkomsten voor de 2017-profielen en de gebruikte kosten, geen algemene marktprijzen of beleidsadviezen.



## Aannames en beperkingen

- Eén knooppunt (NL), zonder netwerkbeperkingen, opslag, import/export of afschakeling van vraag.
- Zowel onshore wind (`wind op land`) als offshore wind (`wind op zee`) zijn opgenomen als afzonderlijke, uitbreidbare technologieën, met afzonderlijke profielen, kosten en capaciteiten. De huidige optimalisatie kiest ongeveer 10,7 GW wind op zee en 0 MW wind op land; beide blijven als aparte opties in de figuur staan. De offshore-investering is gebaseerd op `offwind` uit de kostenbron en sluit de netaansluiting uit.
- 2017 is één representatief weerjaar, terwijl de illustratieve technologiekosten uit de PyPSA-tabel voor 2020 komen. De zonne-, onshore-wind- en offshore-windprofielen worden elk gedeeld door hun eigen maximum in 2017. Daardoor zijn het genormaliseerde profielen, geen gemeten capaciteitsfactoren of geïnstalleerde vermogens.
- De OPSD-bron bevat in 2017 24 ontbrekende zonne-observaties en 26 ontbrekende observaties voor elk windprofiel. Omdat ontbrekende waarden kunnen samenvallen, laat de datastap 50 unieke onvolledige uren weg en weigert jaren met meer dan 1% ontbrekende uren. De resterende 8.710 uren worden voor jaarlijkse kosten en emissies gewogen met `8760 / 8710`; dit is een jaarinschatting, geen reconstructie van de ontbrekende uren.
- De CO₂-limiet van 20 Mt is een instelbare scenarioaanname, geen onderbouwd Nederlands beleidsbudget. Pas `model.co2_limit_tonnes` in `config.yaml` aan of gebruik `python sensitivity.py` om de uitkomst bij andere limieten te bekijken.
- Kosten zijn illustratieve aannames uit de open PyPSA technology-data-tabel. Investeringen zijn geannualiseerd met 7% discontovoet en de opgegeven levensduur; brandstof-, emissie- en vaste/variabele kosten volgen de tabel. De gasprijs in C is 1,5 maal de basisprijs.
- Alle vijf technologieën zijn uitbreidbaar. De CO₂-limiet geldt voor de operationele emissies van het gemodelleerde jaar.

## Databronnen

- **Vraag, zon, wind op land en wind op zee:** Open Power System Data, *Time series*, versie 2020-10-06, 60-minutenbestand: [dataset en documentatie](https://data.open-power-system-data.org/time_series/2020-10-06/), [DOI 10.25832/time_series/2020-10-06](https://doi.org/10.25832/time_series/2020-10-06). De dataset documenteert CC BY 4.0 waar mogelijk; sommige brongegevens kunnen eigen licentievoorwaarden hebben. Controleer die voorwaarden bij hergebruik en vermeld Open Power System Data en de onderliggende bronnen.
- **Illustratieve technologiekosten:** [PyPSA technology-data, costs_2020.csv](https://github.com/PyPSA/technology-data/blob/master/outputs/costs_2020.csv). De code in de repository valt onder GPL-3.0; de tabel vermeldt per waarde de onderliggende bron en die bronnen kunnen afzonderlijke voorwaarden hebben.
- **Solver:** HiGHS, gratis open-source optimalisatiesolver.
