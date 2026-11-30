# EU Company Registry Lookup (France, Norway, Finland, Czechia)

Look up companies in **official government registers** and get one clean, identical record per company, whichever country it comes from. Search by company name or by registration number, in four registries at once.

**What you get per company:** legal name, registration number, VAT number, status (active / inactive), legal form, incorporation and dissolution dates, registered address, industry codes (NACE / NAF) and description, employee count or band, website, officers (France), previous names, and a link to the official registry page.

## Why this Actor

- **Official sources only.** Data comes straight from the governments' own open APIs, not from scraped third-party sites. Nothing breaks because a website changed its layout, and no proxies are needed.
- **One schema for four countries.** The same fields in the same format, so you can merge French, Norwegian, Finnish and Czech companies in one spreadsheet or CRM import.
- **Pay only for results.** You pay per company returned. Searches that find nothing cost nothing, and failed registry requests are not charged.

## Use cases

- **KYC / KYB and supplier checks:** confirm a company exists, is active, and matches its VAT number and address.
- **Lead lists:** pull companies by name keyword, filter to active ones, and export to CSV or your CRM.
- **CRM enrichment:** turn a list of registration numbers into full records with addresses and industry codes.
- **Monitoring:** schedule a run to catch status changes (bankruptcy, dissolution) of customers or suppliers.

## Coverage

| Country | Registry | Lookup by |
|---|---|---|
| France | INSEE Sirene + RNE via recherche-entreprises.api.gouv.fr | name, SIREN / SIRET |
| Norway | Brønnøysund Enhetsregisteret | name, organisasjonsnummer |
| Finland | PRH / YTJ open data | name, Y-tunnus (business ID) |
| Czechia | ARES (Ministry of Finance) | name, IČO |

More EU registries with free official APIs will be added based on requests. Open an issue to ask for one.

## Input

```json
{
  "searchTerms": ["equinor", "michelin"],
  "registrationNumbers": ["NO:923609016", "CZ:45274649"],
  "countries": ["FR", "NO", "FI", "CZ"],
  "maxResultsPerQuery": 20,
  "activeOnly": true
}
```

- `searchTerms`: names or keywords, searched in every selected country.
- `registrationNumbers`: exact lookups. Prefix with the country (`NO:`, `FR:`, `FI:`, `CZ:`) to query only that registry.
- `maxResultsPerQuery`: caps results (and cost) per term and country.
- `activeOnly`: skip dissolved or bankrupt companies.
- `includeRawData`: adds the untouched registry response under `raw`.

## Output example

```json
{
  "country": "NO",
  "registry": "Brønnøysund Enhetsregisteret (data.brreg.no)",
  "registrationNumber": "923609016",
  "vatNumber": "NO923609016MVA",
  "name": "EQUINOR ASA",
  "legalForm": "Allmennaksjeselskap",
  "status": "active",
  "incorporationDate": "1972-09-18",
  "dissolutionDate": null,
  "address": {"street": "Forusbeen 50", "postalCode": "4035", "city": "STAVANGER", "country": "NO", "full": "Forusbeen 50, 4035 STAVANGER"},
  "industryCodes": ["06.100", "06.200"],
  "industryDescription": "Utvinning av råolje",
  "employees": 21182,
  "website": "https://www.equinor.com",
  "officers": [],
  "previousNames": ["STATOIL ASA"],
  "sourceUrl": "https://virksomhet.brreg.no/nb/oppslag/enheter/923609016",
  "query": "equinor"
}
```

## Pricing

Pay per event: **$0.004 per company record** ($4 per 1,000). No start fee. Set a maximum cost per run in the Apify Console and the Actor stops cleanly when it reaches it.

## Notes

- `employees` is an exact count in Norway and an INSEE size band code in France (for example `12` = 20–49 employees); Finland and Czechia do not publish it in these APIs.
- `legalForm` is a code in France (INSEE "nature juridique") and Czechia (ARES "právní forma"), and a description in Norway and Finland.
- The data is public-sector open data (France: Licence Ouverte 2.0; Norway: NLOD; Finland: CC BY 4.0; Czechia: open data). Personal data on officers is published by the French registry; use it in line with GDPR.

## Development

```bash
pip install -r requirements-dev.txt
pytest
apify run --input '{"searchTerms": ["equinor"], "countries": ["NO"]}'
```
