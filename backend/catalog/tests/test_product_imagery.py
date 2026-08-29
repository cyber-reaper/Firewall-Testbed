"""`Product.image` names a drawing, and the drawing has to be there.

The storefront paints a product from `Product.image` alone: the slug becomes a CSS mask over
`frontend/public/products/<image>.svg`. A mask whose file is missing is not a blank — the browser
drops the mask and paints the element solid, so a typo in the seed would put a coloured rectangle
on the catalogue rather than an obvious hole. That failure is invisible to `tsc` and to `next
build`, which is why it is asserted here instead.

The set is also checked for being a *set*: one grid, one stroke weight, one colour source, no
fills. A line-illustration family stops looking designed the moment one member is drawn at a
different weight, and a reader of a paper figure sees that immediately.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from catalog.models import PLACEHOLDER_IMAGE, Product

pytestmark = pytest.mark.django_db

REPO_ROOT = Path(__file__).resolve().parents[3]
PRODUCTS_DIR = REPO_ROOT / "frontend" / "public" / "products"
MANIFEST = REPO_ROOT / "frontend" / "src" / "components" / "ui" / "product-image.tsx"

# The contract every drawing in the set is held to.
VIEW_BOX = 'viewBox="0 0 48 48"'
STROKE_WIDTH = 'stroke-width="1.5"'
STROKE_COLOUR = 'stroke="currentColor"'


def _drawings() -> list[Path]:
    return sorted(PRODUCTS_DIR.glob("*.svg"))


def test_every_seeded_product_has_a_drawing() -> None:
    missing = [
        f"{product.sku} ({product.slug}) wants products/{product.image}.svg"
        for product in Product.objects.all()
        if not (PRODUCTS_DIR / f"{product.image}.svg").is_file()
    ]
    assert not missing, "Seeded products name illustrations that do not exist:\n  " + "\n  ".join(
        missing
    )


def test_the_fallback_drawing_exists() -> None:
    # Every unrecognised slug lands here, so this one file is the difference between a product
    # with no artwork rendering as a neutral frame and rendering as a solid block.
    assert (PRODUCTS_DIR / f"{PLACEHOLDER_IMAGE}.svg").is_file()


def test_the_drawings_are_one_designed_set() -> None:
    assert len(_drawings()) >= 13, "The seeded catalogue plus the fallback is thirteen drawings."
    for svg in _drawings():
        markup = svg.read_text(encoding="utf-8")
        assert VIEW_BOX in markup, f"{svg.name}: every drawing shares one 48-unit grid."
        assert STROKE_WIDTH in markup, f"{svg.name}: one stroke weight across the set."
        assert STROKE_COLOUR in markup, f"{svg.name}: colour comes from the page, not the file."
        # A hard-coded fill is the one thing that cannot survive a theme change: it stays visible
        # on a light panel and disappears on a dark one.
        fills = set(re.findall(r'fill="([^"]*)"', markup))
        assert fills <= {"none"}, f"{svg.name}: unexpected fill {sorted(fills - {'none'})}"
        assert "<title>" in markup, f"{svg.name}: a drawing opened on its own should name itself."


def test_the_frontend_manifest_matches_the_directory() -> None:
    """The frontend cannot read the directory, so it keeps a list. This is what keeps it honest.

    `productImageUrl` falls back to the placeholder for any slug it does not recognise, which
    means a drawing added to `public/products/` but not to `KNOWN_IMAGES` would silently never be
    used — a bug with no symptom other than the wrong picture.
    """
    source = MANIFEST.read_text(encoding="utf-8")
    listed = set(re.findall(r'^  "([a-z0-9-]+)",$', source, flags=re.MULTILINE))
    listed.add(PLACEHOLDER_IMAGE)  # referenced through FALLBACK_IMAGE, not as a literal
    on_disk = {svg.stem for svg in _drawings()}
    assert listed == on_disk, (
        f"KNOWN_IMAGES and public/products/ disagree. Only in the manifest: "
        f"{sorted(listed - on_disk)}. Only on disk: {sorted(on_disk - listed)}."
    )
