# Fotoportfolio

Een statische fotoportfolio in drie talen: Engels op `/`, Nederlands op `/nl/`,
Frans op `/fr/`. Geen database, geen server, geen abonnement.

- **Kosten:** €0 (gratis subdomein; een eigen domeinnaam is optioneel).
- **Hosting:** Cloudflare, gekoppeld aan deze GitHub-repo.
- **Geen buildstap nodig bij de hosting:** HTML en beelden staan klaar in de repo.

---

## Snel bekijken

```bash
cd portfolio
python3 scripts/server.py
```

Open <http://127.0.0.1:8080>. Gebruik dit script in plaats van
`python3 -m http.server`: de site linkt zonder `.html` (zoals `/lijnen`), en dat
lost de standaardserver niet op.

---

## Hoe het in elkaar zit

| Pad | Wat |
|---|---|
| `albums.json` | Structuur: welke reeksen, welke foto's, waar ze staan |
| `teksten/en.json`, `nl.json`, `fr.json` | Alle woorden per taal |
| `scripts/bouw.py` | Verkleint de foto's en schrijft alle pagina's |
| `templates/` | De vier sjablonen (home, reeks, over, contact) |
| `assets/` | Eén stylesheet en één script, zonder externe afhankelijkheden |
| `beelden/` | Gegenereerd: miniaturen (900 px) en grote versies (1600 px) |
| `index.html`, `lijnen.html`, … | Gegenereerd — niet met de hand aanpassen |
| `nl/`, `fr/` | Gegenereerde pagina's per taal |
| `_headers`, `_redirects` | Cache-, beveiligings- en omleidingsregels |

De foto's staan **niet** in deze repo: `albums.json` verwijst naar je bestaande
fotomappen. Eén keer verwerken, drie talen gebruiken dezelfde beelden.

### Adressen

| | Engels | Nederlands | Frans |
|---|---|---|---|
| Home | `/` | `/nl/` | `/fr/` |
| Over | `/about` | `/nl/over` | `/fr/a-propos` |
| Contact | `/contact` | `/nl/contact` | `/fr/contact` |
| Reeks | `/lijnen` | `/nl/lijnen` | `/fr/lijnen` |

De oude Nederlandse adressen (`/over`, `/reeks-lijnen`, …) verwijzen via
`_redirects` door naar `/nl/`.

---

## Iets aanpassen

### Een tekst

Alle woorden staan in `teksten/<taal>.json`: navigatie, taglines, bio,
contacttekst, reeksintro's en de beschrijving (alt-tekst) van elke foto.

Na een wijziging:

```bash
python3 scripts/bouw.py
```

### Een foto toevoegen of vervangen

1. Zet de JPEG in de map van de reeks (het veld `bron` in `albums.json`).
2. Voeg de bestandsnaam toe aan `selectie`.
3. Bouwen met `python3 scripts/bouw.py`.

Het script slaat onveranderde foto's over. Nieuwe of gewijzigde beelden krijgen
een vingerafdruk in de bestandsnaam, zodat niemand een oude versie uit de cache
ziet. Oude bestanden worden opgeruimd.

### De volgorde van een reeks

De volgorde in `selectie` is de volgorde op de pagina. De galerij verdeelt de
foto's in rijen met gelijke hoogte (zie `REEKS_K` bovenaan `bouw.py`).

### Een nieuwe foto als opener

```json
"hero": { "album": "lijnen", "bestand": "IMG_8428.jpg" }
```

De alt-tekst van de opener staat per taal in `teksten/*.json` onder `hero_alt`.

### Een taal toevoegen

Maak `teksten/de.json`, voeg `"de"` toe aan `talen` in `albums.json`, en zet in
`bouw.py` de `TAAL_LABEL`/`NAV_LABEL`-vermeldingen aan. De rest volgt.

## Bezoek meten

Cloudflare Web Analytics is voorbereid: zet een token in `albums.json` onder
`cf_analytics_token` en de snippet verschijnt op elke pagina. Zonder token
gebeurt er niets.

Het is cookieloos en volgt geen individuen, dus er is geen cookiebanner nodig.
Het enige dat de pagina dan laadt is één script van `static.cloudflareinsights.com`.

---

## Publiceren

```bash
git add -A
git commit -m "..."
git push
```

Cloudflare bouwt en publiceert automatisch. Na ongeveer een minuut staat de
wijziging live.

---

## Waar je op moet letten

- **Metadata wordt verwijderd.** De WebP-bestanden bevatten geen EXIF, dus geen
  GPS of cameragegevens online.
- **Originelen blijven lokaal.** De grootste versie is 1600 px.
- **Auteursrecht.** De voettekst zegt dat de beelden beschermd zijn; de
  contactpagina legt uit hoe iemand toestemming vraagt.
- **Geen comments.** Bewust: dat vraagt opslag en moderatie en levert voor een
  portfolio zelden iets op. Contact loopt via de contactpagina.
- **Vertalingen.** De Engelse en Franse teksten zijn een eerste versie — lees ze
  na, vooral de Franse.
- **Limieten.** Cloudflare staat 20.000 bestanden en 25 MB per bestand toe.

---

## Nog te doen

- [ ] Engelse en Franse teksten nalezen
- [ ] Bio-alinea over lijn, licht en stilstand (optioneel)
- [ ] Deelknop in de lichtbak (optioneel)
- [ ] Eigen domein (optioneel)
