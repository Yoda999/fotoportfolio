# Fotoportfolio

Een statische fotoportfolio: geen database, geen server, geen abonnement.
Drie reeksen, een over-pagina, een lichtbak en geoptimaliseerde beelden.

- **Kosten:** €0 (gratis subdomein `*.pages.dev`; een eigen domeinnaam is optioneel).
- **Hosting:** Cloudflare Pages, gekoppeld aan een GitHub-repo.
- **Geen buildstap nodig:** de HTML en beelden staan klaar in de repo.

---

## Snel bekijken

```bash
cd portfolio
python3 scripts/server.py
```

Open <http://127.0.0.1:8080>. Gebruik dit script in plaats van
`python3 -m http.server`: de site linkt zonder `.html` (zoals `/reeks-milaan`),
en dat lost de standaardserver niet op.

---

## Hoe het in elkaar zit

| Pad | Wat |
|---|---|
| `albums.json` | Alle inhoud: naam, contact, teksten, reeksen, welke foto's |
| `scripts/bouw.py` | Verkleint de foto's naar WebP en schrijft de HTML |
| `templates/` | De drie sjablonen (home, reeks, over) |
| `assets/` | Eén stylesheet en één script, zonder externe afhankelijkheden |
| `beelden/` | Gegenereerd: miniaturen (900 px) en grote versies (2000 px) |
| `index.html`, `over.html`, `contact.html`, `reeks-*.html` | Gegenereerd — niet met de hand aanpassen |
| `_headers` | Beveiligings- en cacheheaders voor Cloudflare Pages |

De foto's zelf staan **niet** in deze map: `albums.json` verwijst naar je
bestaande fotomappen. Dat houdt de repo klein en je archief op één plek.

---

## Iets aanpassen

### Naam, e-mail en teksten

Alles staat in het `site`-blok van `albums.json`:

```json
"site": {
  "naam": "Dominique Dysers",
  "email": "dominique.dysers@gmail.com",
  "tagline": "Het gewone,\nmaar dan kloppend.",
  ...
}
```

`tagline` mag uit twee regels bestaan (`\n` = regeleinde).

### Foto's toevoegen of vervangen

1. Zet de geëxporteerde JPEG's in de map die bij de reeks hoort
   (het veld `bron` in `albums.json`).
2. Voeg de bestandsnaam toe aan `selectie`, of laat `selectie` weg om
   álle foto's uit die map te gebruiken.
3. Bouwen:

   ```bash
   python3 scripts/bouw.py
   ```

Het script slaat foto's die al verwerkt zijn over. Nieuwe of gewijzigde foto's
krijgen automatisch een nieuwe bestandsnaam (een korte vingerafdruk), zodat
bezoekers nooit een oude versie uit hun cache zien. Oude bestanden worden
opgeruimd.

Alles opnieuw verwerken (bijvoorbeeld na het aanpassen van de kwaliteit):

```bash
python3 scripts/bouw.py --force
```

### Omslagfoto van een reeks

Het veld `omslag` verwijst naar een bestandsnaam uit die reeks:

```json
"omslag": "Valenicia_2024_ (10 van 37).jpg"
```

### Grote foto op de home

```json
"hero": {
  "album": "lijnen",
  "bestand": "IMG_8428.jpg",
  "alt": "Mensen dansen op een plein in Milaan"
}
```

### Alt-teksten (aanbevolen)

Standaard krijgt elke foto een algemene beschrijving. Eigen teksten:

```json
"beschrijvingen": {
  "IMG_8428.jpg": "Leeg perron in het station van Milaan, een gele lijn wijst naar de horizon"
}
```

Die tekst verschijnt ook in de lichtbak.

### Fotokwaliteit

Bovenaan `scripts/bouw.py`:

```python
THUMB_MAX = 900        # breedte van de miniaturen in het raster
VOL_MAX = 2000         # breedte van de grote versie in de lichtbak
KWALITEIT_THUMB = 80
KWALITEIT_VOL = 82
```

## Contact en gebruik

De contactpagina legt uit wat de voorwaarden zijn om een beeld te gebruiken en
opent een mail met een vooraf ingevuld sjabloon. In de lichtbak staat bij elke
foto een link **Gebruik aanvragen** die de reeks en de beschrijving al invult.

Er zijn bewust geen comments: dat vraagt opslag en moderatie, en levert voor
een portfolio zelden iets op.

---

## Publiceren

### 1. Repo op GitHub

Maak een lege repo aan (publiek of privé — beide werken) en push deze map:

```bash
cd portfolio
git init
git add .
git commit -m "Fotoportfolio"
git branch -M main
git remote add origin git@github.com:GEBRUIKER/REPO.git
git push -u origin main
```

### 2. Cloudflare Pages koppelen

1. Dashboard → **Workers & Pages** → **Create** → **Pages** →
   **Connect to Git**.
2. Kies de repo. Geef Cloudflare toegang tot die repo als daarom gevraagd wordt.
3. Bij de buildinstellingen:
   - **Framework preset:** None
   - **Build command:** leeg laten
   - **Build output directory:** `/`
4. **Save and Deploy**.

Je krijgt een adres als `https://fotoportfolio.<account>.workers.dev`. Elke push naar `main`
publiceert automatisch opnieuw.

Zet daarna in `albums.json` je adres:

```json
"basis_url": "https://fotoportfolio.dominique-dysers.workers.dev"
```

Dan worden de voorbeeldafbeeldingen (`og:image`) absolute URL's, wat nodig is
voor mooie linkpreviews op sociale media. Opnieuw bouwen en pushen.

### 3. Eigen domein (optioneel, enige echte kost)

**Custom domains** → **Set up a domain**. De domeinnaam zelf kost ongeveer
€10–15 per jaar; bij Cloudflare Registrar betaal je enkel de kostprijs.
Zonder eigen domein blijft alles gratis.

---

## Waar je op moet letten

- **Metadata wordt verwijderd.** Het script schrijft nieuwe WebP-bestanden
  zonder EXIF, dus GPS-coördinaten en cameragegevens gaan niet mee online.
- **Originelen blijven lokaal.** Er komt nooit een volledige resolutie in de
  repo; de grootste versie is 2000 px.
- **Auteursrecht.** De voettekst zegt dat de beelden beschermd zijn. Wil je
  sterker aandringen, zet dan een watermerk in je export — niet in de site.
- **Cache.** Beelden worden een jaar gecacht, maar omdat elke wijziging een
  nieuwe bestandsnaam krijgt, is dat veilig. HTML wordt na 10 minuten
  ververst; na een deploy zie je de nieuwe versie dus meteen tot binnen
  enkele minuten.
- **Limieten.** Cloudflare Pages (gratis) staat 20.000 bestanden en 25 MB per
  bestand toe — deze site zit daar ver onder.

---

## Nog te doen

- [x] `naam` en `email` ingevuld in `albums.json`
- [ ] De selectie per reeks nakijken (nu staat er een eerste greep in)
- [ ] Alt-teksten aanvullen
- [ ] Repo pushen en Pages koppelen
