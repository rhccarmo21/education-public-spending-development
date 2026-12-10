# Education, Public Spending and Development

**Data Science for Public Policy | Data Engineering |
Reproducible Research**

## Project overview

An exploratory international study of the associations
between public education expenditure, secondary school
enrollment and economic development.

The project combines data engineering, data governance,
comparative public policy research and descriptive
statistical analysis.

## Research design

The original analytical panel covers 217 individual
economies from 2000 to 2023, with 5,208 economy-year
records. Aggregate entities are excluded from the
economy-level analysis.

The four World Development Indicators are:

| Indicator | WDI code |
| --- | --- |
| Government expenditure on education (% of GDP) | SE.XPD.TOTL.GD.ZS |
| Secondary school enrollment (gross %) | SE.SEC.ENRR |
| GDP per capita, PPP (constant international dollars) | NY.GDP.PCAP.PP.KD |
| GDP growth (annual %) | NY.GDP.MKTP.KD.ZG |

The main association analysis covers 2010-2021.
Comparative samples use common observation periods.

Missing values are preserved rather than imputed.

## Architecture

| Module | Responsibility |
| --- | --- |
| wdi_pipeline | Source extraction and normalization |
| entity_dimension | Economy and aggregate classification |
| reference_dimensions | Reference metadata and overrides |
| analytical_panel | Economy-year panel construction |
| exploratory_analysis | Coverage and descriptive statistics |
| comparative_analysis | Comparative statistics and SVG charts |

The workflow uses explicit data contracts, SHA-256
integrity checks and versioned analytical outputs.

## Technical verification

The original institutional workflow demonstrated:

- 25,536 normalized indicator-year observations.
- 49 passing automated tests.
- Six successfully executed processing modules.
- 22 byte-identical research artifacts reproduced
  across two computers.
- Three historical source files authenticated against
  the official distribution.

The portfolio candidate also passed all 49 tests
in a separate validation environment.

These are reported verification results from the
original development process, not claims of independent
scientific replication.

## Technology stack

Python 3.12.16, uv, Ruff, pytest and Git.

The analytical code uses the Python standard library,
with no declared third-party runtime dependencies.

## Local code validation

From a source checkout:

```bash
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

The original research workflow requires additional
institutional inputs that are not distributed here.

See [Data availability](data/README.md).

## Source and provenance

World Bank, World Development Indicators (WDI).

Historical distribution: WDI_CSV_2025_07_02.zip.

The preserved observation, series metadata and
footnote files were authenticated on 2026-12-06.

Source: https://data.worldbank.org/

Educational indicators originate from the UNESCO
Institute for Statistics, as documented in WDI.

## Methodological limitations

This is descriptive and exploratory research,
not causal inference or policy impact evaluation.

Pooled and within-economy correlations are distinguished,
but common time effects are not controlled.

The selected samples are not representative of
the entire world population.

The GDP PPP metadata contains a discrepancy between
2017 and 2021. The best-supported interpretation
is the 2021 reference year. No values were rescaled.

## Reproducibility scope

The code preserves the original research baseline.

Some generated reports retain verification statuses
that were current when the original analysis ran.
Historical source authentication was subsequently
completed.

Public end-to-end reproduction has not been
demonstrated without the preserved institutional
catalog and metadata snapshot.

## Development transparency

AI assistance was used in architecture design,
implementation, testing, documentation and
research interpretation.

## License

Original source code and automated tests are
licensed under MIT. See [LICENSE](LICENSE)
for the complete terms and scope.

Third-party data, metadata and dependencies
remain subject to their respective terms.

No general license is granted for the remaining
documentation or research products.

## Documentation status

Existing release documentation retained. Reported verification results refer to the original development baseline; this editorial update does not re-run tests or establish equivalence between local and public revisions.

---

## Historical project documentation

The following material reproduces the previously published README in its original language. It records historical project descriptions, methods, reported results and execution instructions, not a new validation. Where it conflicts with the current overview, the discrepancy remains open for project-level review. Historical claims, links, commands and dependencies have not been independently verified.

# Education, Public Spending and Development

**Data Science for Public Policy | Data Engineering |
Reproducible Research**

## Overview

An exploratory international study of the associations
between public education expenditure, secondary school
enrollment and economic development.

The project combines data engineering, data governance,
comparative public policy research and descriptive
statistical analysis.

## Research design

The original analytical panel covers 217 individual
economies from 2000 to 2023, with 5,208 economy-year
records. Aggregate entities are excluded from the
economy-level analysis.

The four World Development Indicators are:

| Indicator | WDI code |
| --- | --- |
| Government expenditure on education (% of GDP) | SE.XPD.TOTL.GD.ZS |
| Secondary school enrollment (gross %) | SE.SEC.ENRR |
| GDP per capita, PPP (constant international dollars) | NY.GDP.PCAP.PP.KD |
| GDP growth (annual %) | NY.GDP.MKTP.KD.ZG |

The main association analysis covers 2010-2021.
Comparative samples use common observation periods.

Missing values are preserved rather than imputed.

## Architecture

| Module | Responsibility |
| --- | --- |
| wdi_pipeline | Source extraction and normalization |
| entity_dimension | Economy and aggregate classification |
| reference_dimensions | Reference metadata and overrides |
| analytical_panel | Economy-year panel construction |
| exploratory_analysis | Coverage and descriptive statistics |
| comparative_analysis | Comparative statistics and SVG charts |

The workflow uses explicit data contracts, SHA-256
integrity checks and versioned analytical outputs.

## Technical verification

The original institutional workflow demonstrated:

- 25,536 normalized indicator-year observations.
- 49 passing automated tests.
- Six successfully executed processing modules.
- 22 byte-identical research artifacts reproduced
  across two computers.
- Three historical source files authenticated against
  the official distribution.

The portfolio candidate also passed all 49 tests
in a separate validation environment.

These are reported verification results from the
original development process, not claims of independent
scientific replication.

## Technology stack

Python 3.12.16, uv, Ruff, pytest and Git.

The analytical code uses the Python standard library,
with no declared third-party runtime dependencies.

## Local code validation

From a source checkout:

```bash
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

The original research workflow requires additional
institutional inputs that are not distributed here.

See [Data availability](data/README.md).

## Source and provenance

World Bank, World Development Indicators (WDI).

Historical distribution: WDI_CSV_2025_07_02.zip.

The preserved observation, series metadata and
footnote files were authenticated on 2026-12-06.

Source: https://data.worldbank.org/

Educational indicators originate from the UNESCO
Institute for Statistics, as documented in WDI.

## Methodological limitations

This is descriptive and exploratory research,
not causal inference or policy impact evaluation.

Pooled and within-economy correlations are distinguished,
but common time effects are not controlled.

The selected samples are not representative of
the entire world population.

The GDP PPP metadata contains a discrepancy between
2017 and 2021. The best-supported interpretation
is the 2021 reference year. No values were rescaled.

## Reproducibility scope

The code preserves the original research baseline.

Some generated reports retain verification statuses
that were current when the original analysis ran.
Historical source authentication was subsequently
completed.

Public end-to-end reproduction has not been
demonstrated without the preserved institutional
catalog and metadata snapshot.

## Development transparency

AI assistance was used in architecture design,
implementation, testing, documentation and
research interpretation.

## License

Original source code and automated tests are
licensed under MIT. See [LICENSE](LICENSE)
for the complete terms and scope.

Third-party data, metadata and dependencies
remain subject to their respective terms.

No general license is granted for the remaining
documentation or research products.
