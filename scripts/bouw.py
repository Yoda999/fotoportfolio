#!/usr/bin/env python3
"""Bouwt de fotoportfolio in het Engels, Nederlands en Frans.

- `albums.json` bevat de structuur: welke foto's, in welke reeks, en waar ze staan.
- `teksten/<taal>.json` bevat alle woorden: navigatie, teksten, reeksen, alt-teksten.
- De beelden worden één keer gemaakt en door alle talen gedeeld.

Engels staat op `/`, Nederlands op `/nl/`, Frans op `/fr/`.

Gebruik:
    python3 scripts/bouw.py            # alleen wat nieuw of gewijzigd is
    python3 scripts/bouw.py --force    # alle beelden opnieuw

Vereist: Python 3.9+ en Pillow.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import sys
import unicodedata
import urllib.parse
from datetime import date
from pathlib import Path
from string import Template

try:
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover
    sys.exit("Pillow ontbreekt. Installeer met: pip install pillow")

ROOT = Path(__file__).resolve().parent.parent
BEELDEN = ROOT / "beelden"
TEMPLATES = ROOT / "templates"
TEKSTEN = ROOT / "teksten"
CONFIG = ROOT / "albums.json"

THUMB_MAX = 900
VOL_MAX = 1600
KWALITEIT_THUMB = 80
KWALITEIT_VOL = 82
HERO_MAX = 1600
KWALITEIT_HERO = 84
REEKS_K = 3.2

VARIANT_REEKS = f"r{THUMB_MAX}-{VOL_MAX}-{KWALITEIT_THUMB}-{KWALITEIT_VOL}"
VARIANT_HERO = f"h{HERO_MAX}-{KWALITEIT_HERO}"

TAAL_LABEL = {"nl": "Taal", "en": "Language", "fr": "Langue"}
NAV_LABEL = {
    "nl": "Hoofdnavigatie",
    "en": "Main navigation",
    "fr": "Navigation principale",
}


# --- hulpjes ---------------------------------------------------------------


def esc(tekst: str) -> str:
    return html.escape(str(tekst), quote=True)


def slug(naam: str) -> str:
    s = Path(naam).stem.lower()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:64] or "foto"


def cache_stempel(pad: Path, variant: str = "") -> str:
    """Vingerafdruk van bron + verwerkingsinstellingen.

    Zo krijgt een foto een nieuwe naam wanneer de bron verandert, maar ook
    wanneer de resolutie of kwaliteit verandert — anders blijven bezoekers de
    oude versie uit hun cache zien.
    """
    stat = pad.stat()
    ruw = f"{stat.st_mtime_ns}:{stat.st_size}:{variant}".encode()
    return hashlib.sha1(ruw).hexdigest()[:8]


def lees_afbeelding(pad: Path) -> Image.Image:
    with Image.open(pad) as bron:
        beeld = ImageOps.exif_transpose(bron)
        if beeld.mode in ("RGBA", "LA") or (
            beeld.mode == "P" and "transparency" in beeld.info
        ):
            beeld = beeld.convert("RGBA")
            achtergrond = Image.new("RGB", beeld.size, (247, 247, 245))
            achtergrond.paste(beeld, mask=beeld.split()[-1])
            return achtergrond
        return beeld.convert("RGB")


def verklein(beeld: Image.Image, max_zijde: int) -> Image.Image:
    kopie = beeld.copy()
    kopie.thumbnail((max_zijde, max_zijde), Image.LANCZOS)
    return kopie


def bewaar_webp(beeld: Image.Image, pad: Path, kwaliteit: int) -> None:
    pad.parent.mkdir(parents=True, exist_ok=True)
    beeld.save(pad, "WEBP", quality=kwaliteit, method=6)


def foto_bestanden(album: dict) -> list[Path]:
    bron = Path(album["bron"]).expanduser()
    if not bron.is_dir():
        sys.exit(f"Map niet gevonden voor reeks '{album['slug']}': {bron}")

    selectie = album.get("selectie")
    if selectie:
        bestanden = [bron / naam for naam in selectie]
        ontbreekt = [str(p) for p in bestanden if not p.is_file()]
        if ontbreekt:
            sys.exit(
                "Deze bestanden staan in albums.json maar niet in de map:\n  "
                + "\n  ".join(ontbreekt)
            )
        return bestanden

    extensies = {".jpg", ".jpeg", ".png", ".webp"}
    return sorted(
        p for p in bron.iterdir() if p.is_file() and p.suffix.lower() in extensies
    )


# --- adressen --------------------------------------------------------------


def reeks_slug(tekst: dict, slug_: str) -> str:
    """De slug mag per taal verschillen (zout / salt / sel)."""
    album = tekst.get("albums", {}).get(slug_, {})
    return album.get("slug") or slug_


def url(tekst: dict, pagina: str, slug_: str | None = None) -> str:
    if pagina == "reeks" and slug_ is not None:
        slug_ = reeks_slug(tekst, slug_)
    prefix = tekst["prefix"]
    if pagina == "home":
        return f"{prefix}/" if prefix else "/"
    pad = tekst["paden"][pagina]
    if slug_ is not None:
        pad = pad.format(slug=slug_)
    return f"{prefix}/{pad}"


def bestand(tekst: dict, pagina: str, slug_: str | None = None) -> Path:
    if pagina == "reeks" and slug_ is not None:
        slug_ = reeks_slug(tekst, slug_)
    map_ = ROOT / tekst["prefix"].strip("/")
    if pagina == "home":
        return map_ / "index.html"
    pad = tekst["paden"][pagina]
    if slug_ is not None:
        pad = pad.format(slug=slug_)
    return map_ / f"{pad}.html"


def schrijf(pad: Path, inhoud: str) -> None:
    pad.parent.mkdir(parents=True, exist_ok=True)
    pad.write_text(inhoud, encoding="utf-8")


def absoluut(site: dict, pad: str) -> str:
    basis = str(site.get("basis_url", "")).rstrip("/")
    return f"{basis}{pad}" if basis else pad


# --- beeldverwerking -------------------------------------------------------


def verwerk_album(album: dict, force: bool) -> list[dict]:
    uit_map = BEELDEN / album["slug"]
    fotos: list[dict] = []
    gebruikt: dict[str, int] = {}
    verwacht: set[str] = set()

    for nummer, bron in enumerate(foto_bestanden(album), start=1):
        basis = slug(bron.name)
        if basis in gebruikt:
            gebruikt[basis] += 1
            basis = f"{basis}-{gebruikt[basis]}"
        else:
            gebruikt[basis] = 1

        naam = f"{basis}-{cache_stempel(bron, VARIANT_REEKS)}"
        thumb_pad = uit_map / "t" / f"{naam}.webp"
        vol_pad = uit_map / "v" / f"{naam}.webp"
        verwacht.add(f"{naam}.webp")

        if force or not (thumb_pad.exists() and vol_pad.exists()):
            beeld = lees_afbeelding(bron)
            bewaar_webp(verklein(beeld, THUMB_MAX), thumb_pad, KWALITEIT_THUMB)
            bewaar_webp(verklein(beeld, VOL_MAX), vol_pad, KWALITEIT_VOL)
            print(f"  · {album['slug']}: {bron.name}")

        with Image.open(vol_pad) as v:
            vol_w, vol_h = v.size
        with Image.open(thumb_pad) as t:
            thumb_w, thumb_h = t.size

        fotos.append(
            {
                "bron": bron.name,
                "nummer": nummer,
                "thumb": thumb_pad.relative_to(ROOT).as_posix(),
                "vol": vol_pad.relative_to(ROOT).as_posix(),
                "thumb_w": thumb_w,
                "thumb_h": thumb_h,
                "vol_w": vol_w,
                "vol_h": vol_h,
            }
        )

    for sub in ("t", "v"):
        map_pad = uit_map / sub
        if not map_pad.is_dir():
            continue
        for bestaand in map_pad.glob("*.webp"):
            if bestaand.name not in verwacht:
                bestaand.unlink()

    return fotos


def verwerk_hero(hero: dict, albums: dict[str, dict]) -> dict:
    album = albums.get(hero["album"])
    if album is None:
        sys.exit(f"Hero verwijst naar onbekende reeks: {hero['album']}")

    bron = Path(album["bron"]).expanduser() / hero["bestand"]
    if not bron.is_file():
        sys.exit(f"Hero-foto niet gevonden: {bron}")

    uit = BEELDEN / f"hero-{cache_stempel(bron, VARIANT_HERO)}.webp"
    if not uit.exists():
        bewaar_webp(verklein(lees_afbeelding(bron), HERO_MAX), uit, KWALITEIT_HERO)
    for oud in BEELDEN.glob("hero*.webp"):
        if oud != uit:
            oud.unlink()

    with Image.open(uit) as b:
        breed, hoog = b.size

    return {"url": uit.relative_to(ROOT).as_posix(), "w": breed, "h": hoog}


# --- HTML-blokken ----------------------------------------------------------


def nav_html(tekst: dict, pagina: str) -> str:
    items = [
        ("reeksen", url(tekst, "home") + "#reeksen", pagina in ("home", "reeks")),
        ("over", url(tekst, "over"), pagina == "over"),
        ("contact", url(tekst, "contact"), pagina == "contact"),
    ]
    regels = []
    for sleutel, href, actief in items:
        attr = ' aria-current="page"' if actief else ""
        regels.append(f'    <a href="{esc(href)}"{attr}>{esc(tekst["nav"][sleutel])}</a>')
    return "\n".join(regels)


def taalwissel(tekst: dict, pagina: str, slug_: str | None, alle: dict) -> str:
    delen = []
    for code, t in alle.items():
        href = url(t, pagina, slug_)
        if code == tekst["taal"]:
            delen.append(
                f'<a href="{esc(href)}" lang="{t["html_lang"]}" hreflang="{t["html_lang"]}"'
                f' aria-current="true">{code.upper()}</a>'
            )
        else:
            delen.append(
                f'<a href="{esc(href)}" lang="{t["html_lang"]}" hreflang="{t["html_lang"]}">'
                f"{code.upper()}</a>"
            )
    label = TAAL_LABEL.get(tekst["taal"], "Taal")
    return f'<span class="talen" aria-label="{label}">' + "".join(delen) + "</span>"


def hreflang(site: dict, pagina: str, slug_: str | None, alle: dict) -> str:
    regels = []
    for code, t in alle.items():
        regels.append(
            f'<link rel="alternate" hreflang="{code}"'
            f' href="{esc(absoluut(site, url(t, pagina, slug_)))}">'
        )
    standaard = alle["en"]
    regels.append(
        f'<link rel="alternate" hreflang="x-default"'
        f' href="{esc(absoluut(site, url(standaard, pagina, slug_)))}">'
    )
    return "\n".join(regels)


def figuur(foto: dict, ratio: float, reeks: str, alt: str) -> str:
    alt_ = esc(alt)
    return (
        f'      <figure class="foto" style="flex:{ratio:.4f} 1 0">\n'
        f'        <a href="{esc(foto["vol"])}" data-vol="{esc(foto["vol"])}"'
        f' data-w="{foto["vol_w"]}" data-h="{foto["vol_h"]}"'
        f' data-alt="{alt_}" data-reeks="{esc(reeks)}" aria-label="{alt_}">\n'
        f'          <img src="{esc(foto["thumb"])}" width="{foto["thumb_w"]}"'
        f' height="{foto["thumb_h"]}" alt="{alt_}" loading="lazy" decoding="async" draggable="false">\n'
        "        </a>\n"
        "      </figure>"
    )


def rijen(fotos: list[dict], reeks: str, alt_voor) -> str:
    groepen: list[list[tuple[dict, float]]] = []
    huidig: list[tuple[dict, float]] = []
    som = 0.0

    for foto in fotos:
        ratio = foto["vol_w"] / foto["vol_h"]
        huidig.append((foto, ratio))
        som += ratio
        if som >= REEKS_K:
            groepen.append(huidig)
            huidig, som = [], 0.0
    if huidig:
        groepen.append(huidig)

    blokken = []
    for nummer, groep in enumerate(groepen):
        laatste = nummer == len(groepen) - 1
        som = sum(r for _, r in groep)
        vuller = ""
        if laatste and som < REEKS_K * 0.9:
            vuller = (
                f'      <div class="vuller" style="flex:{REEKS_K - som:.4f} 1 0"'
                ' aria-hidden="true"></div>\n'
            )
        figuren = "\n".join(figuur(f, r, reeks, alt_voor(f)) for f, r in groep)
        blokken.append(f'    <div class="rij">\n{figuren}\n{vuller}    </div>')

    return "\n".join(blokken)


def reeks_kaart(album: dict, fotos: list[dict], tekst: dict, omslag_url: str, omslag: dict) -> str:
    albumtekst = tekst["albums"][album["slug"]]
    alt = esc(tekst["albums"][album["slug"]]["beschrijvingen"].get(omslag["bron"], ""))
    return (
        f'      <a class="reeks" href="{esc(url(tekst, "reeks", album["slug"]))}">\n'
        '        <figure class="reeks-beeld">\n'
        f'          <img src="{esc(omslag_url)}" width="{omslag["thumb_w"]}"'
        f' height="{omslag["thumb_h"]}" alt="{alt}" loading="lazy" decoding="async">\n'
        "        </figure>\n"
        '        <div class="reeks-tekst">\n'
        f'          <h3>{esc(albumtekst["titel"])}</h3>\n'
        f'          <p>{esc(tekst["meta_reeks"].format(jaar=album["jaar"], aantal=len(fotos)))}</p>\n'
        "        </div>\n"
        "      </a>"
    )


def reeks_nav(albums: list[dict], huidige: int, tekst: dict) -> str:
    if len(albums) < 2:
        return ""
    vorige = albums[(huidige - 1) % len(albums)]
    volgende = albums[(huidige + 1) % len(albums)]
    return (
        f'    <a class="reeks-nav-item" href="{esc(url(tekst, "reeks", vorige["slug"]))}">\n'
        f'      <span>{esc(tekst["vorige"])}</span>\n'
        f'      <strong>← {esc(tekst["albums"][vorige["slug"]]["titel"])}</strong>\n'
        "    </a>\n"
        f'    <a class="reeks-nav-item reeks-nav-rechts" href="{esc(url(tekst, "reeks", volgende["slug"]))}">\n'
        f'      <span>{esc(tekst["volgende"])}</span>\n'
        f'      <strong>{esc(tekst["albums"][volgende["slug"]]["titel"])} →</strong>\n'
        "    </a>"
    )


def paragrafen(tekst: str, aantal: int = 6) -> str:
    return "\n".join(f"{' ' * aantal}<p>{esc(alinea)}</p>" for alinea in tekst)


def analytics(site: dict) -> str:
    """Cloudflare Web Analytics: geen cookies, geen vingerafdruk.

    De snippet verschijnt pas zodra er een token in albums.json staat.
    """
    token = str(site.get("cf_analytics_token", "")).strip()
    if not token:
        return ""
    return (
        "<script type='module' src='https://static.cloudflareinsights.com/beacon.min.js'"
        f" data-cf-beacon='{{\"token\": \"{esc(token)}\"}}'></script>"
    )


def verificatie_meta(site: dict) -> str:
    regels = []
    google = site.get("google_verification", "")
    bing = site.get("bing_verification", "")
    if google:
        regels.append(f'<meta name="google-site-verification" content="{esc(google)}">')
    if bing:
        regels.append(f'<meta name="msvalidate.01" content="{esc(bing)}">')
    return "\n".join(regels)


def alt_tekst(tekst: dict, album_slug: str, foto: dict) -> str:
    albumtekst = tekst["albums"][album_slug]
    eigen = albumtekst["beschrijvingen"].get(foto["bron"])
    if eigen:
        return eigen
    return tekst["foto_alt"].format(
        nummer=foto["nummer"], reeks=albumtekst["titel"]
    )


def jsonld_script(data: dict) -> str:
    return (
        '<script type="application/ld+json">'
        + json.dumps(data, ensure_ascii=False)
        + "</script>"
    )


def ui_json(site: dict, tekst: dict) -> str:
    data = {
        "email": site["email"],
        "naam": site["naam"],
        "sluiten": tekst["lichtbak"]["sluiten"],
        "vorige": tekst["lichtbak"]["vorige"],
        "volgende": tekst["lichtbak"]["volgende"],
        "gebruik": tekst["lichtbak"]["gebruik"],
        "onderwerp": tekst["lichtbak"]["onderwerp"],
        "bericht": tekst["lichtbak"]["bericht"],
    }
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


# --- hoofdprogramma --------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="Bouwt de fotoportfolio.")
    parser.add_argument("--force", action="store_true", help="alle beelden opnieuw")
    args = parser.parse_args()

    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    site = config["site"]
    albums = config["albums"]
    album_per_slug = {a["slug"]: a for a in albums}

    teksten = {}
    for code in site["talen"]:
        pad = TEKSTEN / f"{code}.json"
        teksten[code] = json.loads(pad.read_text(encoding="utf-8"))

    jaar = str(date.today().year)

    print("Foto's verwerken…")
    verwerkt: dict[str, list[dict]] = {}
    for album in albums:
        print(f"  {album['slug']}")
        verwerkt[album["slug"]] = verwerk_album(album, args.force)

    hero = verwerk_hero(config["hero"], album_per_slug)

    sjablonen = {
        naam: Template((TEMPLATES / f"{naam}.html").read_text(encoding="utf-8"))
        for naam in ("index", "reeks", "over", "contact")
    }

    print("Pagina's schrijven…")
    verwacht: dict[Path, set[str]] = {}

    for code, tekst in teksten.items():
        print(f"  {code}")

        gemeen = {
            "HTML_LANG": tekst["html_lang"],
            "SPRONG": esc(tekst["sprong"]),
            "HOME_URL": esc(url(tekst, "home")),
            "NAV_LABEL": NAV_LABEL.get(code, "Navigatie"),
            "NAAM": esc(site["naam"]),
            "EMAIL": esc(site["email"]),
            "JAAR": jaar,
            "OG_LOCALE": tekst["og_locale"],
            "UI_JSON": ui_json(site, tekst),
            "VOET_KLEIN": esc(tekst["voet_klein"]),
            "ROBOTS_META": "index,follow,max-image-preview:large",
            "ANALYTICS": analytics(site),
            "VERIFICATIE": verificatie_meta(site),
        }

        # home
        kaarten = []
        for album in albums:
            fotos = verwerkt[album["slug"]]
            omslag = next(
                (f for f in fotos if f["bron"] == album.get("omslag")), fotos[0]
            )
            kaarten.append(
                reeks_kaart(album, fotos, tekst, omslag["thumb"], omslag)
            )

        home = sjablonen["index"].substitute(
            **gemeen,
            TITEL=esc(f"{site['naam']} — {tekst['beroep']}"),
            OMSCHRIJVING=esc(tekst["intro"]),
            CANONICAL=esc(absoluut(site, url(tekst, "home"))),
            HREFLANG=hreflang(site, "home", None, teksten),
            OG_BEELD=esc(absoluut(site, "/" + hero["url"])),
            ETIKET=esc(tekst["etiket"]),
            TAGLINE="<br>".join(esc(regel) for regel in tekst["tagline"].split("\n")),
            INTRO=esc(tekst["intro"]),
            KNOP_REEKSEN=esc(tekst["knop_reeksen"]),
            HERO_URL="/" + hero["url"],
            HERO_W=hero["w"],
            HERO_H=hero["h"],
            HERO_ALT=esc(tekst["hero_alt"]),
            KOP_REEKSEN=esc(tekst["kop_reeksen"]),
            AANTAL_REEKSEN=str(len(albums)).zfill(2),
            REEKSEN="\n".join(kaarten),
            KOP_OVER=esc(tekst["kop_over"]),
            BIO_KORT=esc(tekst["bio_kort"]),
            LINK_OVER=esc(tekst["link_over"]),
            JSONLD=jsonld_script(
                {
                    "@context": "https://schema.org",
                    "@type": "Person",
                    "name": site["naam"],
                    "jobTitle": tekst["etiket"],
                    "description": tekst["bio_kort"],
                    "url": absoluut(site, url(tekst, "home")),
                    "email": f"mailto:{site['email']}",
                    "knowsLanguage": list(teksten.keys()),
                }
            ),
            OVER_URL=esc(url(tekst, "over")),
            NAV=nav_html(tekst, "home"),
            TAALWISSEL=taalwissel(tekst, "home", None, teksten),
        )
        p = bestand(tekst, "home")
        schrijf(p, home)
        verwacht.setdefault(p.parent, set()).add(p.name)

        # over
        over = sjablonen["over"].substitute(
            **gemeen,
            NAV=nav_html(tekst, "over"),
            TAALWISSEL=taalwissel(tekst, "over", None, teksten),
            TITEL=esc(f"{tekst['kop_over']} — {site['naam']}"),
            OMSCHRIJVING=esc(tekst["over"]["bio"][0]),
            CANONICAL=esc(absoluut(site, url(tekst, "over"))),
            HREFLANG=hreflang(site, "over", None, teksten),
            KOP_OVER=esc(tekst["kop_over"]),
            ROL=esc(tekst["over"]["rol"]),
            BIO=paragrafen(tekst["over"]["bio"]),
            STATEMENT=paragrafen(tekst["over"]["statement"]),
            JSONLD=jsonld_script(
                {
                    "@context": "https://schema.org",
                    "@type": "Person",
                    "name": site["naam"],
                    "jobTitle": tekst["over"]["rol"],
                    "description": " ".join(tekst["over"]["bio"]),
                    "url": absoluut(site, url(tekst, "over")),
                    "email": f"mailto:{site['email']}",
                }
            ),
        )
        p = bestand(tekst, "over")
        schrijf(p, over)
        verwacht.setdefault(p.parent, set()).add(p.name)

        # contact
        contact_tekst = tekst["contact"]
        mailto = (
            f"mailto:{site['email']}"
            f"?subject={urllib.parse.quote(contact_tekst['mail_onderwerp'])}"
            f"&body={urllib.parse.quote(contact_tekst['mail_bericht'])}"
        )
        contact = sjablonen["contact"].substitute(
            **gemeen,
            NAV=nav_html(tekst, "contact"),
            TAALWISSEL=taalwissel(tekst, "contact", None, teksten),
            TITEL=esc(f"{tekst['nav']['contact']} — {site['naam']}"),
            OMSCHRIJVING=esc(contact_tekst["alineas"][0]),
            CANONICAL=esc(absoluut(site, url(tekst, "contact"))),
            HREFLANG=hreflang(site, "contact", None, teksten),
            KOP_CONTACT=esc(tekst["nav"]["contact"]),
            CONTACT_INTRO=esc(contact_tekst["intro"]),
            CONTACT_ALINEAS=paragrafen(contact_tekst["alineas"]),
            CONTACT_LIJST_TITEL=esc(contact_tekst["lijst_titel"]),
            CONTACT_LIJST="\n".join(
                f"        <li>{esc(item)}</li>" for item in contact_tekst["lijst"]
            ),
            CONTACT_NA=esc(contact_tekst["na"]),
            CONTACT_KNOP=esc(contact_tekst["knop"]),
            CONTACT_KLEIN=esc(contact_tekst["klein"]),
            MAILTO=esc(mailto),
            JSONLD=jsonld_script(
                {
                    "@context": "https://schema.org",
                    "@type": "ContactPage",
                    "name": f"{tekst['nav']['contact']} — {site['naam']}",
                    "url": absoluut(site, url(tekst, "contact")),
                }
            ),
        )
        p = bestand(tekst, "contact")
        schrijf(p, contact)
        verwacht.setdefault(p.parent, set()).add(p.name)

        # reeksen
        for teller, album in enumerate(albums):
            fotos = verwerkt[album["slug"]]
            albumtekst = tekst["albums"][album["slug"]]

            def alt_voor(foto, album=album, tekst=tekst):
                return alt_tekst(tekst, album["slug"], foto)

            omslag = next(
                (f for f in fotos if f["bron"] == album.get("omslag")), fotos[0]
            )
            pagina = sjablonen["reeks"].substitute(
                **gemeen,
                NAV=nav_html(tekst, "reeks"),
                TAALWISSEL=taalwissel(tekst, "reeks", album["slug"], teksten),
                TITEL=esc(f"{albumtekst['titel']} — {site['naam']}"),
                OMSCHRIJVING=esc(albumtekst["intro"]),
                CANONICAL=esc(absoluut(site, url(tekst, "reeks", album["slug"]))),
                HREFLANG=hreflang(site, "reeks", album["slug"], teksten),
                OG_BEELD=esc(absoluut(site, "/" + omslag["vol"])),
                KRUIMEL=esc(tekst["kruimel"]),
                REEKS_TITEL=esc(albumtekst["titel"]),
                INTRO=esc(albumtekst["intro"]),
                META=esc(
                    tekst["meta_reeks"].format(jaar=album["jaar"], aantal=len(fotos))
                ),
                FIGUREN=rijen(fotos, albumtekst["titel"], alt_voor),
                NAVIGATIE=reeks_nav(albums, teller, tekst),
                JSONLD=jsonld_script(
                    {
                        "@context": "https://schema.org",
                        "@type": "ImageGallery",
                        "name": albumtekst["titel"],
                        "description": albumtekst["intro"],
                        "url": absoluut(site, url(tekst, "reeks", album["slug"])),
                        "author": {"@type": "Person", "name": site["naam"]},
                        "image": [
                            {
                                "@type": "ImageObject",
                                "contentUrl": absoluut(site, "/" + f["vol"]),
                                "name": alt_tekst(tekst, album["slug"], f),
                                "creator": {"@type": "Person", "name": site["naam"]},
                            }
                            for f in fotos
                        ],
                    }
                ),
            )
            p = bestand(tekst, "reeks", album["slug"])
            schrijf(p, pagina)
            verwacht.setdefault(p.parent, set()).add(p.name)

    # sitemap en robots
    basis = site["basis_url"].rstrip("/")
    vandaag = date.today().isoformat()
    regels = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
        ' xmlns:xhtml="http://www.w3.org/1999/xhtml"'
        ' xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">',
    ]
    for code, tekst in teksten.items():
        paginas = [("home", None), ("over", None), ("contact", None)]
        paginas += [("reeks", a["slug"]) for a in albums]
        for pagina, slug_ in paginas:
            loc = absoluut(site, url(tekst, pagina, slug_))
            regels.append("  <url>")
            regels.append(f"    <loc>{esc(loc)}</loc>")
            regels.append(f"    <lastmod>{vandaag}</lastmod>")
            for ander, t2 in teksten.items():
                alt_loc = absoluut(site, url(t2, pagina, slug_))
                regels.append(
                    f'    <xhtml:link rel="alternate" hreflang="{ander}"'
                    f' href="{esc(alt_loc)}"/>'
                )
            if pagina == "reeks":
                for foto in verwerkt[slug_]:
                    regels.append("    <image:image>")
                    regels.append(
                        f"      <image:loc>{esc(absoluut(site, '/' + foto['vol']))}</image:loc>"
                    )
                    regels.append(
                        f"      <image:title>{esc(alt_tekst(tekst, slug_, foto))}</image:title>"
                    )
                    regels.append("    </image:image>")
            regels.append("  </url>")
    regels.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(regels) + "\n", encoding="utf-8")

    (ROOT / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\nSitemap: " + basis + "/sitemap.xml\n",
        encoding="utf-8",
    )

    # opruimen: pagina's en beeldmappen die niet meer bestaan
    for map_pad, namen in verwacht.items():
        for bestaand in map_pad.glob("*.html"):
            # verificatiebestanden van zoekmachines nooit opruimen
            if bestaand.name.startswith("google"):
                continue
            if bestaand.name not in namen:
                bestaand.unlink()
                print(f"  · verwijderd: {bestaand.relative_to(ROOT)}")
    for map_pad in BEELDEN.iterdir():
        if map_pad.is_dir() and map_pad.name not in album_per_slug:
            shutil.rmtree(map_pad)
            print(f"  · verwijderd: beelden/{map_pad.name}")

    totaal = sum(p.stat().st_size for p in BEELDEN.rglob("*.webp"))
    print(
        f"Klaar: {sum(len(v) for v in verwerkt.values())} foto's, "
        f"{len(teksten)} talen, {totaal / 1_048_576:.1f} MB aan beelden."
    )
    print("Lokaal bekijken:  python3 scripts/server.py  →  http://127.0.0.1:8080")


if __name__ == "__main__":
    main()
