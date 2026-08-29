"""`Product.image` names a photograph, and the photograph has to be there.

The storefront paints a product from `Product.image` alone: the slug becomes
`frontend/public/products/<image>.jpg`. A file that is missing renders as the "no photograph"
frame, which is deliberate and visible, but a *seeded* product reaching that frame is a data
defect rather than a legitimate empty. Neither `tsc` nor `next build` can see it, because the path
is assembled at runtime from a database column, so it is asserted here.

The set is also checked for being a set. Twelve photographs shot by twelve different people become
a catalogue only if they are cropped to one shape and one size; a grid where the tiles are
different aspect ratios reads as broken before a reader has looked at any single product.

`CREDITS.md` is checked because it is a licence obligation and not documentation. Nine of the
twelve are CC BY or CC BY-SA, where attribution is a condition of use, so a photograph that is
present with no credit row is a licence violation that a test can catch and a reviewer will not.
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

import pytest

from catalog.models import Product
from core.repo import repo_root, requires_checkout

pytestmark = [pytest.mark.django_db, requires_checkout]

# Resolved by what the directory contains rather than by counting parents: the backend
# container's Django tree is `/app`, so `parents[3]` there is `/`. See `core/repo.py`.
REPO_ROOT = repo_root()
PRODUCTS_DIR = REPO_ROOT / "frontend" / "public" / "products"
CREDITS = PRODUCTS_DIR / "CREDITS.md"
MANIFEST = REPO_ROOT / "frontend" / "src" / "components" / "ui" / "product-image.tsx"

EXPECTED_SIZE = (1000, 750)


def _photographs() -> list[Path]:
    return sorted(PRODUCTS_DIR.glob("*.jpg"))


def _jpeg_size(path: Path) -> tuple[int, int]:
    """Width and height from the SOF marker. Pillow is a frontend-asset dependency the backend
    test suite has no reason to acquire, and a JPEG header is twenty lines to walk."""
    data = path.read_bytes()
    offset = 2
    while offset < len(data):
        if data[offset] != 0xFF:
            break
        marker = data[offset + 1]
        if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
            height, width = struct.unpack(">HH", data[offset + 5 : offset + 9])
            return width, height
        offset += 2 + struct.unpack(">H", data[offset + 2 : offset + 4])[0]
    raise AssertionError(f"{path.name}: no JPEG frame header")


def test_every_seeded_product_has_a_photograph() -> None:
    missing = [
        f"{product.sku} ({product.slug}) wants products/{product.image}.jpg"
        for product in Product.objects.all()
        if not (PRODUCTS_DIR / f"{product.image}.jpg").is_file()
    ]
    assert not missing, "Seeded products name photographs that do not exist:\n  " + "\n  ".join(
        missing
    )


def test_the_photographs_are_one_cropped_set() -> None:
    photographs = _photographs()
    assert len(photographs) == 12, "One photograph per seeded product."
    for photograph in photographs:
        assert _jpeg_size(photograph) == EXPECTED_SIZE, (
            f"{photograph.name} is {_jpeg_size(photograph)}, not {EXPECTED_SIZE}. Recrop it: a "
            f"catalogue grid of mixed aspect ratios reads as broken."
        )
        # 400 KB is roughly four times what a 1000x750 photograph needs at quality 84. Past that
        # the file is either uncompressed or much larger than the page will ever display.
        assert photograph.stat().st_size < 400_000, f"{photograph.name} is unnecessarily large."


def test_every_photograph_is_credited() -> None:
    credits = CREDITS.read_text(encoding="utf-8")
    uncredited = [p.name for p in _photographs() if f"`{p.name}`" not in credits]
    assert not uncredited, (
        "Photographs with no row in CREDITS.md: " + ", ".join(uncredited) + ". Most of this set is "
        "CC BY or CC BY-SA, where attribution is a licence condition rather than a courtesy."
    )


def test_the_frontend_manifest_matches_the_directory() -> None:
    """The frontend cannot read the directory, so it keeps a list. This keeps the list honest.

    `productImageUrl` returns null for any slug it does not recognise, so a photograph added to
    `public/products/` but never added to `KNOWN_IMAGES` would silently never be used: a bug whose
    only symptom is a product showing the empty frame while its file sits right there.
    """
    source = MANIFEST.read_text(encoding="utf-8")
    listed = set(re.findall(r'^  "([a-z0-9-]+)",$', source, flags=re.MULTILINE))
    on_disk = {photograph.stem for photograph in _photographs()}
    assert listed == on_disk, (
        f"KNOWN_IMAGES and public/products/ disagree. Only in the manifest: "
        f"{sorted(listed - on_disk)}. Only on disk: {sorted(on_disk - listed)}."
    )
