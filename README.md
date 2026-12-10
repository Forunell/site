# Artem — portfolio

A Ukrainian-language portfolio covering eight projects.

- Web applications — FormaStore, DealPilot and BookNest.
- Data and automation — FlowDesk Bot, DataForge and Excel Data Cleaning.
- Research — B2B Supplier Research and Telegram Advertising Research.

The site uses static HTML, CSS and JavaScript. `projects.js` defines the catalog and the case pages. Research and data cases include their original reports and tables in `assets/`. Application cases describe local demo workflows and link to their source repositories.

## Local preview

Run `python3 -m http.server 4170` from the repository root and open `http://localhost:4170/`.

## GitHub Pages

Serve the repository root from the publishing branch configured in Settings → Pages. Set `productionUrl` in `profile.js` to the final public site URL if canonical and social image URLs are needed.

## Live statistics

Start the same site with the Python server when you need the administration panel:

```sh
python3 server.py --ask-password
```

Enter the password at the terminal prompt. Open **Статистика** in the page header and enter that password. The panel shows active browsers over five minutes, unique browsers, views, file download requests and popular cases. It supports the last day, last week or all recorded data. Visits are counted from the time the Python server starts. Browser counts use a first-party identifier. The database does not contain IP addresses.

For a persistent server, set `PORTFOLIO_ADMIN_PASSWORD` through the host's secret settings and start `python3 server.py --secure-cookies` behind HTTPS. The optional `--database` argument sets the SQLite storage path. The default is `.local/portfolio.sqlite3`, outside the files the server exposes. A static GitHub Pages deployment serves the portfolio without the statistics panel.
