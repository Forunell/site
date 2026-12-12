# Artem · Research, data processing and automation

[Open the portfolio](https://forunell.github.io/site/) · [Browse all eight projects](https://forunell.github.io/site/#work) · [Contact](https://forunell.github.io/site/#contact)

This Ukrainian-language portfolio brings together three independent research and spreadsheet cases and five demonstration applications. The research pages include downloadable workbooks, CSV files and PDF briefs. Each application page shows a local workflow and links to its source.

<a href="https://forunell.github.io/site/"><img src="assets/og-cover.png" width="720" alt="Artem’s portfolio home page with selected projects and links to research and software cases"></a>

## Research and data

- [Excel Data Cleaning](https://forunell.github.io/site/case.html?project=excel-data-cleaning) — inspect a synthetic catalogue, corrected values and rows flagged for review.
- [B2B Supplier Research](https://forunell.github.io/site/case.html?project=b2b-supplier-research) — compare 20 packaging suppliers in Ukraine and Poland.
- [Telegram Advertising Research](https://forunell.github.io/site/case.html?project=telegram-advertising-research) — review channel rates and a forecast with zero actual spend.

## Demonstration applications

- [DataForge](https://forunell.github.io/site/case.html?project=dataforge) — compare two price lists and export review files.
- [FlowDesk Bot](https://forunell.github.io/site/case.html?project=flowdesk) — follow a service ticket from intake to resolution.
- [FormaStore](https://forunell.github.io/site/case.html?project=formastore) — browse a store and simulate checkout.
- [BookNest](https://forunell.github.io/site/case.html?project=booknest) — book and reschedule a barber appointment.
- [DealPilot](https://forunell.github.io/site/case.html?project=dealpilot) — inspect a local CRM dashboard and sales pipeline.

## Implementation and review

The site uses HTML, CSS and JavaScript. [Project data](projects.js) supplies the catalogue and case pages. [Client code](app.js) handles filtering, galleries and navigation. The [assets directory](assets/) contains the screenshots and reports.

To check the site locally, switch between the dark and light themes, filter the catalogue and open a case at desktop and phone widths. Check the gallery, repository link and any document downloads.

## Local preview

Run `python3 -m http.server 4170` from the repository root and open `http://localhost:4170/`.

## GitHub Pages

GitHub Pages serves the repository root from `main`. The optional `productionUrl` in `profile.js` controls canonical and social image URLs.

## Live statistics

Start the same site with the Python server when you need the administration panel:

```sh
python3 server.py --ask-password
```

Enter the password at the terminal prompt. Open **Статистика** in the page header and enter that password. The panel shows active browsers over five minutes, unique browsers, views, file download requests and popular cases. It supports the last day, last week or all recorded data. Visits are counted from the time the Python server starts. Browser counts use a first-party identifier. The database does not contain IP addresses.

For a persistent server, set `PORTFOLIO_ADMIN_PASSWORD` through the host's secret settings and start `python3 server.py --secure-cookies` behind HTTPS. The optional `--database` argument sets the SQLite storage path. The default is `.local/portfolio.sqlite3`, outside the files the server exposes. A static GitHub Pages deployment serves the portfolio without the statistics panel.
