# Wat verandert er in een Nederlands stroomsysteem met een CO₂-limiet als er 1 GW kernenergie bijkomt?

## Uitvoeren

Vereist Python 3.12 of nieuwer (meerdere vastgezette dependencies vereisen Python 3.12)

Installeer eerst Python 3.12 als die nog niet op je computer staat, bijvoorbeeld met het macOS-installatiepakket van [python.org](https://www.python.org/downloads/macos/). Controleer in een terminal dat het commando `python3.12 --version` een versie `3.12.x` toont. Gebruik je de installer van python.org, voer dan ook eenmalig `Install Certificates.command` uit vanuit `Programma's > Python 3.12`; dit configureert certificaten voor HTTPS-downloads.

```bash
python3.12 -m venv .venv312
source .venv312/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python data.py && python run.py
```

`data.py` downloadt de OPSD-uurdata, selecteert 2019 en schrijft `data/nl_2019.csv`. `run.py` lost daarna de scenario's op met PyPSA en HiGHS en schrijft de resultaten naar `results/`.

## Scenario's en figuren

- **A:** CO₂-limiet van 20 miljoen ton, geen kernenergie.
- **B:** dezelfde CO₂-limiet, maximaal 1 GW kernenergie beschikbaar.
- **C:** als B, met 50% hogere gasprijs.

Het model kiest zelf de capaciteit van zon, wind, gas en kernenergie; in B en C is 1 GW kernenergie een bovengrens, geen verplichte investering. De runner maakt `results/capacity_mix.png` (capaciteitsmix) en `results/system_costs.png` (totale jaarlijkse systeemkosten). CSV-bestanden met capaciteiten, kosten en uurdispatch worden ook opgeslagen.

## Aannames en beperkingen

- Eén knooppunt (NL), zonder netwerkbeperkingen, opslag, import/export of afschakeling van vraag.
- De uurlijkse zon- en windproductie wordt gedeeld door de maximumproductie van dat jaar om capaciteitsfactoren tussen 0 en 1 te benaderen. Dit is een vereenvoudiging, geen weers- of capaciteitsmodel.
- 2019 is één representatief jaar; de optimizer modelleert dat jaar als één jaar.
- Kosten zijn illustratieve aannames uit de open PyPSA technology-data-tabel. Investeringen zijn geannualiseerd met 7% discontovoet en de opgegeven levensduur; brandstof-, emissie- en vaste/variabele kosten volgen de tabel. De gasprijs in C is 1,5 maal de basisprijs.
- Alle vier technologieën zijn uitbreidbaar. De CO₂-limiet geldt voor de operationele emissies van het gemodelleerde jaar.

## Databronnen

- **Vraag, zon en wind:** Open Power System Data, *Time series*, versie 2020-10-06, 60-minutenbestand: [dataset en documentatie](https://data.open-power-system-data.org/time_series/2020-10-06/), [DOI 10.25832/time_series/2020-10-06](https://doi.org/10.25832/time_series/2020-10-06). De dataset documenteert CC BY 4.0 waar mogelijk; sommige brongegevens kunnen eigen licentievoorwaarden hebben. Controleer die voorwaarden bij hergebruik en vermeld Open Power System Data en de onderliggende bronnen.
- **Illustratieve technologiekosten:** [PyPSA technology-data, costs_2020.csv](https://github.com/PyPSA/technology-data/blob/master/outputs/costs_2020.csv). De code in de repository valt onder GPL-3.0; de tabel vermeldt per waarde de onderliggende bron en die bronnen kunnen afzonderlijke voorwaarden hebben.
- **Solver:** HiGHS, gratis open-source optimalisatiesolver.
