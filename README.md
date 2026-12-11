# Parfumo for Home Assistant

Looks perfumes up on [Parfumo](https://www.parfumo.com)'s public pages: notes, accords, the community rating, longevity and sillage, the season / occasion / type votes, and the bottle's picture. It can save pictures into `www/parfumo` so your dashboard serves them itself, and it can fill in a todo-list item that you use as a perfume inventory.

No Parfumo account is needed, and the integration never logs in. It reads the same public pages a browser does: one request at a time, at least two seconds apart, and each result is cached for a day.

## Install

1. In the Marketplace (HACS), add this repository as a custom repository of type **Integration**, then download **Parfumo**.
2. Restart Home Assistant.
3. Settings → Devices & services → **Add integration** → **Parfumo**. There is nothing to fill in.

## Actions

### `parfumo.search`

```yaml
action: parfumo.search
data:
  query: Demeter Dirt
  limit: 5
response_variable: found
# found.results: [{name, brand, url, image, year}, …]
```

### `parfumo.lookup`

One perfume, by its Parfumo link or by a search (the first match).

```yaml
action: parfumo.lookup
data:
  query: Burberry London for Men     # or url: https://www.parfumo.com/Perfumes/…
  save_image: true                   # save the picture to www/parfumo
  votes: true                        # also read the community votes
response_variable: p
# p.found, p.perfume: name, brand, url, year, concentration, image, image_local,
#   accords, notes, notes_top, notes_heart, notes_base, rating, longevity, sillage, votes{Season, Occasion, Type, …}
```

### `parfumo.update_todo_item`

Looks a todo item up and writes these lines into its description, keeping every other line (your stars, sizes, notes to yourself):

```text
Brand: Dior
Parfumo: https://www.parfumo.com/Perfumes/Dior/Sauvage_Eau_de_Toilette
Image: /local/parfumo/a28d94-sauvage-eau-de-toilette-dior-1200-1a7fdf06.jpg
Accords: Fresh, Spicy, Synthetic, Citrus, Woody
Notes: Ambrox, Sichuan pepper, Calabrian bergamot, …
Parfumo score: 7.5/10
Longevity: 7.8/10
Sillage: 7.7/10
Season votes: Spring 30%, Summer 27%, Fall 26%, Winter 17%
Occasion votes: Daily 22%, Leisure 20%, Business 17%, …
Type votes: Fresh 25%, Spicy 20%, …
```

It uses the item's existing `Parfumo:` link if it has one, otherwise searches by the item's name. When nothing matches it writes `Parfumo: not found - …` so you can paste the right link and run it again. Pass `url:` to use a different page once without editing the item.

If the page has no accords, notes or picture yet (new or little-known perfumes often don't), the item keeps whatever it already has for those lines instead of having them blanked. Vote lines left over from an earlier, wrong match are removed when the new page has no votes.

```yaml
action: parfumo.update_todo_item
data:
  entity_id: todo.fragrances
  item: Burberry London for Men
  save_image: true
```

These lines are what the [Fragrance Cards](https://github.com/9retirement6irk/homeassistant_cards) perfume cards read.

## Notes

- Pictures are saved under `config/www/parfumo` and served at `/local/parfumo/…`. Home Assistant serves `/local` only if the `www` folder existed when it started; if you had to create it, restart once.
- The vote charts come from a second request in the same session as the perfume page. If Parfumo stops answering it, lookups still save everything else.
- Parfumo's page layout can change; if lookups start coming back empty, open an issue.
- This is an unofficial integration and is not affiliated with Parfumo.

Zero Remote, the Flipper Zero remote, now lives in [homeassistant_flipper](https://github.com/9retirement6irk/homeassistant_flipper).

## Development

```sh
pip install -r requirements_test.txt
pytest
```

The parser and client tests run on made-up HTML shaped like Parfumo's pages, so they need no network. The `update_todo_item` tests start a minimal Home Assistant core and are skipped when `homeassistant` isn't installed.
