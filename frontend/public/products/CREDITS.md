# Product photograph credits

Twelve photographs, one per seeded product, in `frontend/public/products/`. Each is cropped to
1000x750 and re-encoded; nothing else about them is altered.

They were located through [Openverse](https://openverse.org), which indexes openly licensed
images across Flickr, Wikimedia Commons and the WordPress photo directory and returns the
licence and the creator with every result. Only the commercially usable licences were
requested (CC0, Public Domain Mark, CC BY, CC BY-SA), because a research artefact that ships
images has to be able to state, per file, what the licence is and who took it.

Under CC BY and CC BY-SA the attribution below is a licence condition, not a courtesy. The
share-alike clause on a BY-SA photograph applies to that photograph and to adaptations of it;
it does not reach the repository around it.

| File | Photograph | Creator | Licence | Source |
| --- | --- | --- | --- | --- |
| `coffee-bag.jpg` | Kapu coffee bag sealer | skinnydiver | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) | [flickr](https://www.flickr.com/photos/53197929@N00/7165507958) |
| `coffee-beans.jpg` | Roasted Coffee Beans Texture | freestock.ca | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [wikimedia](https://commons.wikimedia.org/w/index.php?curid=20606129) |
| `coffee-cup.jpg` | a time for a cup of coffee | OiMax | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | [flickr](https://www.flickr.com/photos/72396314@N00/2260643716) |
| `cold-brew-bottle.jpg` | Cold Brew Coffee / Bottled | media.digest | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | [flickr](https://www.flickr.com/photos/21712103@N06/12787268155) |
| `gooseneck-kettle.jpg` | Water Poured over Hario V60 | markolaz | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | [flickr](https://www.flickr.com/photos/195403219@N08/52220797396) |
| `burr-grinder.jpg` | Coffee mill | olfiika | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) | [flickr](https://www.flickr.com/photos/73941240@N04/7831480398) |
| `french-press.jpg` | File:Stainless steel french press.png | Shisma | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0) | [wikimedia commons](https://commons.wikimedia.org/wiki/File:Stainless_steel_french_press.png) |
| `espresso-tamper.jpg` | Espresso-Tamper 02 | Olaf Kosinsky | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | [wikimedia](https://commons.wikimedia.org/w/index.php?curid=11579269) |
| `milk-pitcher.jpg` | 20160410 | georgegillams | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) | [flickr](https://www.flickr.com/photos/137198167@N03/26254792162) |
| `desk-mat.jpg` | Susan Kare icon mousepad | namho | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | [flickr](https://www.flickr.com/photos/41894171246@N01/3759833421) |
| `monitor-riser.jpg` | MacBook Air Station | MattsMacintosh | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | [flickr](https://www.flickr.com/photos/48126477@N05/7186476574) |
| `desk-lamp.jpg` | Metal desk lamp and books pile | freestocks.org | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | [flickr](https://www.flickr.com/photos/135396164@N05/42381074432) |

## Two of the twelve are approximations

`monitor-riser.jpg` shows a laptop stand rather than the solid oak monitor riser the catalogue
describes, and `desk-mat.jpg` shows a synthetic desk pad rather than a wool-blend felt one.
Openly licensed photography of specific modern consumer goods is thin, and the alternative was
an unrelated image or a drawing. They are recorded here rather than quietly accepted, because
a reader comparing the catalogue text to the tile will notice.

## Replacing one

Drop a 4:3 JPEG named for the slug into `frontend/public/products/`, add its row above, and run
`pytest backend/catalog/tests/test_product_imagery.py`, which fails if a seeded product names an
image the directory does not hold, or the directory holds one no product names.
