# SOC Brute-Force Reporting Automation

A semi-automated security operations reporting pipeline developed to streamline the collection, processing, enrichment, visualization, and reporting of Windows authentication events. The project combines **Java**, **Python**, **Windows batch scripts**, **MariaDB/MySQL**, **Grafana**, and **Plotly** to support recurring SOC analysis.

> **Portfolio note:** This repository is a sanitized representation of a workflow used in a SOC environment. It does not include production event exports, credentials, host inventories, or confidential reports. Some integrations and paths may require configuration before the code can be run elsewhere.

## Overview

The pipeline focuses on three Windows Security event IDs:

| Event ID | Description |
| --- | --- |
| **4625** | Failed account logon |
| **4776** | Credential validation attempt (commonly associated with NTLM) |
| **4740** | User account locked out |

The workflow reduces repetitive data preparation and report assembly while retaining analyst review for investigation, interpretation, and final quality control.

## Architecture

```text
CrowdStrike Falcon
  |-- Daily event CSV exports
  |-- Host inventory exports
  `-- Weekly reporting artifacts / screenshots
              |
              v
Java + Windows batch scripts
  |-- Process three event streams
  |-- Add date and weekday metadata
  `-- Organize daily and weekly files
              |
              v
Python processing and enrichment
  |-- Merge daily artifacts by event ID
  `-- Enrich records with inventory and location data
              |
       +------+----------------------+
       |                             |
       v                             v
MariaDB / MySQL                 Weekly report pipeline
       |                        |-- Excel tables
       v                        |-- Falcon screenshots
Grafana dashboards              |-- Plotly figures
                                `-- Word report assembly

Additional analytics: daily trends and geographic heatmaps
```

## Technology stack

- **Java 21 and Windows batch scripts:** CSV preparation, multiprocess orchestration, database loading, and file organization.
- **Python:** Data merging, enrichment, browser automation, report generation, and analytics.
- **Selenium:** Browser-driven interaction with the Falcon console in an environment where suitable API access was not available to the project.
- **openpyxl and Excel:** Spreadsheet-based report preparation.
- **Plotly:** Visualizations used in weekly reports.
- **MariaDB/MySQL:** Historical event storage; **phpMyAdmin** was used for database administration.
- **Grafana:** Dashboards over stored security events.

## Workflow

### Daily processing

1. Export the three daily authentication-event CSV artifacts from the designated Falcon view.
2. Place the files in the expected working directory and verify their filenames.
3. Run `MultiprocesoFechaDiaSemana.bat`, which launches the Java date/weekday processing workflow.
4. Store the processed files in weekday folders under the corresponding reporting period.

### Weekly consolidation and database ingestion

1. After the daily files for the reporting period are available, run `JuntarArtefactosDiarios.py` to consolidate them into one CSV per event ID.
2. Export the relevant host inventory and provide the required location reference files.
3. Run `localidades_BruteForceFechaDiaSemanaV2.py` to enrich the consolidated events.
4. Run `AgregarMariaBD.bat` to invoke the Java database-loading process, including event ID attribution.
5. Run `ordenarCarpetas.bat` to organize the resulting artifacts.

### Weekly report assembly

1. Run `falcon_screenshots_v2.py` to capture required console evidence and retrieve the weekly artifact.
2. Prepare the inventory and event files required by `generar_tablas.py` to create Excel tables.
3. Run `generarReporteWordPrimeroV2.py` to assemble the initial Word report.
4. Run `crearGraficasPlotlyV2.py` to generate report figures.
5. Run `crearReporte.py` to insert the figures into the report.
6. Complete analyst review, including recurrent-account identification, investigation of hosts without agents, authentication-method evidence, identity-protection context, and interpretation of charts.

**Automation boundary:** Exports, filename checks, certain console interactions, and investigative conclusions still require operator or analyst involvement. This is not an unattended end-to-end detection or incident-response system.

## Additional analytics

- **`tendenciasDiariasRegresion.py`:** Exploratory daily event trend visualizations using polynomial regression, Savitzky–Golay smoothing, and moving averages. These methods support visual comparison with historical patterns; they are not presented as validated predictive detection models.
- **`crearMapa.py`:** Geographic heatmap visualization of attack-related event distributions, subject to the availability and quality of location attributes.

## Java launchers

The Windows batch files compile and execute Java classes using libraries in `lib/`. The original local environment used a portable JDK; that runtime is intentionally excluded from source control.

| Launcher | Java component | Purpose |
| --- | --- | --- |
| `MultiprocesoFechaDiaSemana.bat` | `MultiProcesoAgregarFechaDiaSemana.java` / `AgregarFechaDiaSemana.java` | Process daily event artifacts and add date metadata |
| `AgregarMariaBD.bat` | `AgregarBD.java` | Load enriched events into the database |
| `ordenarCarpetas.bat` | `ordenarCarpetas.java` | Organize reporting-period files |

## Setup and reproducibility

This repository currently documents an existing Windows-based workflow rather than offering a one-command installation. To reproduce it, a user would need:

1. A compatible Java JDK and the Java dependencies used by the batch launchers.
2. A Python environment with the packages imported by the scripts.
3. A configured MariaDB/MySQL database and, optionally, Grafana.
4. Compatible synthetic CSV inputs and sanitized host/location reference files.
5. Appropriate local browser and Selenium configuration for any browser-driven steps.

**Status:** Exact dependency versions, database schema, example configurations, and synthetic demonstration data will be documented separately. Do not point this project at a production SOC environment without authorization and validation.

## Engineering considerations

- **Portability:** Local batch scripts used a bundled JDK, but the JDK distribution is not committed to Git.
- **Integration constraints:** Browser automation and CSV exports were used where the project did not have suitable Falcon API access. UI changes, authentication requirements, and export-format changes can affect reliability.
- **Data quality:** Consistent filenames, event schemas, and inventory attributes are prerequisites for successful processing.
- **Human oversight:** Analyst validation remains essential for interpreting security events and finalizing conclusions.

## Data security

This portfolio repository excludes real SOC datasets, host inventories, screenshots, customer information, credentials, and generated production reports. Any future sample inputs and screenshots should be synthetic or independently cleared for publication. Review source files and Git history for confidential material before changing repository visibility.

## Project status

The original workflow was used operationally. This repository is being prepared as a sanitized technical portfolio; documentation, reproducible examples, dependency manifests, and structural improvements are planned. No measured time-savings or performance claims are made here without supporting benchmarks.
