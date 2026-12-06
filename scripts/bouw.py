#!/usr/bin/env python3
"""Bouwt de fotoportfolio.

Leest `albums.json`, maakt van elke geselecteerde foto twee WebP-versies
(thumbnail + groot) en schrijft de HTML-pagina's uit de sjablonen in
`templates/`.

Gebruik:
    python3 scripts/bouw.py            # alleen wat nieuw of gewijzigd is
    python3 scripts/bouw.py --force    # alles opnieuw

Vereist: Python 3.9+ en Pillow (`pip install pillow`).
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
CONFIG = ROOT / "albums.json"

THUMB_MAX = 900
VOL_MAX = 2000
KWALITEIT_THUMB = 80
KWALITEIT_VOL = 82
HERO_MAX = 2400
KWALITEIT_HERO = 84
REEKS_K = 3.2


# --- hulpjes ---------------------------------------------------------------


def esc(tekst: str) -> str:
    return html.escape(str(tekst), quote=True)


def slug(naam: str) -> str:
    s = Path(naam).stem.lower()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:64] or "foto"


def cache_stempel(pad: Path) -> str:
    """Korte vingerafdruk van de bron: een gewijzigde foto krijgt een nieuwe naam,
    zodat de browser en de CDN nooit een oude versie blijven tonen."""
    stat = pad.stat()
    ruw = f"{stat.st_mtime_ns}:{stat.st_size}".encode()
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


def bewaar_webp(beeld: Image.Image, pad: Path, kwaliteit: int) -> int:
    pad.parent.mkdir(parents=True, exist_ok=True)
    beeld.save(pad, "WEBP", quality=kwaliteit, method=6)
    return pad.stat().st_size


def foto_bestanden(album: dict) -> list[Path]:
    bron = Path(album["bron"]).expanduser()
    if not bron.is_dir():
        sys.exit(f"Map niet gevonden voor reeks '{album['slug']}': {bron}")

    selectie = album.get("selectie")
    if selectie:
        bestanden = [bron / naam for naam in selectie]
        ontbreekt = [str(p) for p in bestanden if not p.is_file()]
        if ontbreekt:
            sys.exit("Deze bestanden staan in albums.json maar niet in de map:\n  "
                     + "\n  ".join(ontbreekt))
        return bestanden

    extensies = {".jpg", ".jpeg", ".png", ".webp"}
    return sorted(
        p for p in bron.iterdir() if p.is_file() and p.suffix.lower() in extensies
    )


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

        naam = f"{basis}-{cache_stempel(bron)}"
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

        beschrijvingen = album.get("beschrijvingen", {})
        alt = beschrijvingen.get(bron.name) or (
            f"Foto {nummer} uit de reeks {album['titel']}"
        )

        fotos.append(
            {
                "bron": bron.name,
                "thumb": thumb_pad.relative_to(ROOT).as_posix(),
                "vol": vol_pad.relative_to(ROOT).as_posix(),
                "thumb_w": thumb_w,
                "thumb_h": thumb_h,
                "vol_w": vol_w,
                "vol_h": vol_h,
                "alt": alt,
            }
        )

    # oude, niet meer gebruikte bestanden opruimen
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

    uit = BEELDEN / f"hero-{cache_stempel(bron)}.webp"
    if not uit.exists():
        beeld = lees_afbeelding(bron)
        bewaar_webp(verklein(beeld, HERO_MAX), uit, KWALITEIT_HERO)
    for oud in BEELDEN.glob("hero*.webp"):
        if oud != uit:
            oud.unlink()

    with Image.open(uit) as b:
        breed, hoog = b.size

    return {
        "url": uit.relative_to(ROOT).as_posix(),
        "w": breed,
        "h": hoog,
        "alt": hero.get("alt", ""),
    }


# --- HTML ------------------------------------------------------------------


def figuur(foto: dict, ratio: float, reeks: str) -> str:
    alt = esc(foto["alt"])
    return (
        f'      <figure class="foto" style="flex:{ratio:.4f} 1 0">\n'
        f'        <a href="{esc(foto["vol"])}" data-vol="{esc(foto["vol"])}"'
        f' data-w="{foto["vol_w"]}" data-h="{foto["vol_h"]}"'
        f' data-alt="{alt}" data-reeks="{esc(reeks)}" aria-label="Vergroot: {alt}">\n'
        f'          <img src="{esc(foto["thumb"])}" width="{foto["thumb_w"]}"'
        f' height="{foto["thumb_h"]}" alt="{alt}" loading="lazy" decoding="async">\n'
        "        </a>\n"
        "      </figure>"
    )


def rijen(fotos: list[dict], reeks: str) -> str:
    """Verdeelt de foto's in rijen met gelijke hoogte (justified).

    Elke rij krijgt zoveel beelden tot de som van hun breedte/hoogte-verhoudingen
    ongeveer REEKS_K haalt. Binnen een rij is de hoogte dan gelijk, zonder bij te
    snijden. De laatste rij krijgt een onzichtbare vuller zodat de beelden niet
    uitvergroot worden.
    """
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
        figuren = "\n".join(figuur(f, r, reeks) for f, r in groep)
        blokken.append(f'    <div class="rij">\n{figuren}\n{vuller}    </div>')

    return "\n".join(blokken)


def reeks_kaart(album: dict, fotos: list[dict]) -> str:
    omslag = next((f for f in fotos if f["bron"] == album.get("omslag")), fotos[0])
    return (
        f'      <a class="reeks" href="reeks-{album["slug"]}">\n'
        '        <figure class="reeks-beeld">\n'
        f'          <img src="{esc(omslag["thumb"])}" width="{omslag["thumb_w"]}"'
        f' height="{omslag["thumb_h"]}" alt="{esc(omslag["alt"])}"'
        ' loading="lazy" decoding="async">\n'
        "        </figure>\n"
        '        <div class="reeks-tekst">\n'
        f'          <h3>{esc(album["titel"])}</h3>\n'
        f'          <p>{esc(album["jaar"])} · {len(fotos)} foto\'s</p>\n'
        "        </div>\n"
        "      </a>"
    )


def reeks_nav(albums: list[dict], huidige: int) -> str:
    if len(albums) < 2:
        return ""
    vorige = albums[(huidige - 1) % len(albums)]
    volgende = albums[(huidige + 1) % len(albums)]
    return (
        f'    <a class="reeks-nav-item" href="reeks-{vorige["slug"]}">\n'
        '      <span>Vorige reeks</span>\n'
        f'      <strong>← {esc(vorige["titel"])}</strong>\n'
        "    </a>\n"
        f'    <a class="reeks-nav-item reeks-nav-rechts" href="reeks-{volgende["slug"]}">\n'
        '      <span>Volgende reeks</span>\n'
        f'      <strong>{esc(volgende["titel"])} →</strong>\n'
        "    </a>"
    )


def absoluut(site: dict, pad: str) -> str:
    """Maakt van een relatief pad een absolute URL, voor og:image.
    Zonder basis_url blijft het pad relatief (werkt lokaal, niet op sociale media)."""
    basis = str(site.get("basis_url", "")).rstrip("/")
    return f"{basis}/{pad}" if basis else pad


def paragrafen(tekst: str) -> str:
    return "\n".join(f"      <p>{esc(alinea)}</p>" for alinea in tekst)


# --- hoofdprogramma --------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="Bouwt de fotoportfolio.")
    parser.add_argument("--force", action="store_true", help="alles opnieuw verwerken")
    args = parser.parse_args()

    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    site = config["site"]
    album_lijst = config["albums"]
    album_per_slug = {a["slug"]: a for a in album_lijst}
    jaar = str(date.today().year)

    print("Foto's verwerken…")
    verwerkt: dict[str, list[dict]] = {}
    for album in album_lijst:
        print(f"  {album['titel']}")
        verwerkt[album["slug"]] = verwerk_album(album, args.force)

    hero = verwerk_hero(config["hero"], album_per_slug)

    print("Pagina's schrijven…")
    sjablonen = {
        naam: Template((TEMPLATES / f"{naam}.html").read_text(encoding="utf-8"))
        for naam in ("index", "reeks", "over", "contact")
    }

    # home
    kaarten = "\n".join(
        reeks_kaart(album, verwerkt[album["slug"]]) for album in album_lijst
    )
    home = sjablonen["index"].substitute(
        NAAM=esc(site["naam"]),
        EMAIL=esc(site["email"]),
        TAGLINE="<br>".join(esc(regel) for regel in site["tagline"].split("\n")),
        INTRO=esc(site["intro"]),
        BIO_KORT=esc(site["bio_kort"]),
        OMSCHRIJVING=esc(site["bio_kort"]),
        HERO_URL=esc(hero["url"]),
        OG_BEELD=esc(absoluut(site, hero["url"])),
        HERO_W=hero["w"],
        HERO_H=hero["h"],
        HERO_ALT=esc(hero["alt"]),
        AANTAL_REEKSEN=str(len(album_lijst)).zfill(2),
        REEKSEN=kaarten,
        JAAR=jaar,
    )
    (ROOT / "index.html").write_text(home, encoding="utf-8")

    # over
    over = sjablonen["over"].substitute(
        NAAM=esc(site["naam"]),
        EMAIL=esc(site["email"]),
        BIO_KORT=esc(site["bio_kort"]),
        BIO=paragrafen(site["bio_lang"]),
        STATEMENT=paragrafen(site["statement"]),
        JAAR=jaar,
    )
    (ROOT / "over.html").write_text(over, encoding="utf-8")

    # contact
    import urllib.parse

    onderwerp = "Gebruik van een foto"
    bericht = (
        "Hallo,\n\n"
        "Ik wil graag een foto gebruiken.\n\n"
        "Reeks en foto:\n"
        "Waarvoor:\n"
        "Waar:\n"
        "Hoe lang:\n"
        "Commercieel: ja/nee\n\n"
        "Met vriendelijke groet,\n"
    )
    contact = sjablonen["contact"].substitute(
        NAAM=esc(site["naam"]),
        EMAIL=esc(site["email"]),
        MAILTO=f"mailto:{site['email']}?subject={urllib.parse.quote(onderwerp)}"
        f"&body={urllib.parse.quote(bericht)}",
        JAAR=jaar,
    )
    (ROOT / "contact.html").write_text(contact, encoding="utf-8")

    # reekspagina's
    for teller, album in enumerate(album_lijst):
        fotos = verwerkt[album["slug"]]
        omslag = next((f for f in fotos if f["bron"] == album.get("omslag")), fotos[0])
        pagina = sjablonen["reeks"].substitute(
            NAAM=esc(site["naam"]),
            EMAIL=esc(site["email"]),
            TITEL=esc(album["titel"]),
            INTRO=esc(album["intro"]),
            OMSLOG_URL=esc(omslag["vol"]),
            OG_BEELD=esc(absoluut(site, omslag["vol"])),
            META=esc(
                " · ".join(
                    filter(
                        None,
                        [album["jaar"], album.get("plaats"), f"{len(fotos)} foto's"],
                    )
                )
            ),
            FIGUREN=rijen(fotos, album["titel"]),
            NAVIGATIE=reeks_nav(album_lijst, teller),
            JAAR=jaar,
        )
        (ROOT / f"reeks-{album['slug']}.html").write_text(pagina, encoding="utf-8")

    # reeksen die niet meer in albums.json staan, opruimen
    for oud in ROOT.glob("reeks-*.html"):
        if oud.stem[len("reeks-"):] not in album_per_slug:
            oud.unlink()
            print(f"  · verwijderd: {oud.name}")
    for map_pad in BEELDEN.iterdir():
        if map_pad.is_dir() and map_pad.name not in album_per_slug:
            shutil.rmtree(map_pad)
            print(f"  · verwijderd: beelden/{map_pad.name}")

    # verslag
    totaal = sum(p.stat().st_size for p in BEELDEN.rglob("*.webp"))
    print(
        f"Klaar: {sum(len(v) for v in verwerkt.values())} foto's, "
        f"{totaal / 1_048_576:.1f} MB aan beelden."
    )
    print("Lokaal bekijken:  python3 scripts/server.py  →  http://127.0.0.1:8080")


if __name__ == "__main__":
    main()
