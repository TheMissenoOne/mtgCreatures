# MTG Creatures

Magic: The Gathering creature cards converted into unofficial D&D 5e stat blocks. A rules-based converter derives challenge rating, traits and actions from each card; the wording is polished offline with AI assistance while the numbers stay machine-checked.

Live site: https://themissenoone.github.io/mtgCreatures/

## Layout

- `backend/` - the generator (Scryfall data to stat blocks, flavor tooling)
- `data/` - source inputs and the committed Ravnica fixture; `data/flavor/` holds the flavor cache
- `site/` - the static site (plain HTML, CSS and native ES modules; no framework, no bundler)
- `tests/` - output validation

## Build and preview locally

```sh
python main.py --fixture        # build site/data from the committed Ravnica fixture
pip install -r requirements.txt   # once: fastembed + numpy (first --all run downloads a ~130 MB model and embeds ~18k cards; later runs reuse data/cache)
python main.py --all            # download Scryfall's Oracle Cards bulk file and build every paper creature
python tests/test_output.py     # validate the generated output
python backend/flavor.py check  # validate the flavor cache
python3 -m http.server -d site 8000
```

Then open http://localhost:8000/. All URLs in the site are relative so it also works under a subpath.

## Flavor cache

The prose of traits and actions is rewritten offline; every number is replaced by a placeholder first, so the rewrite cannot change it. Results live in `data/flavor/cache.json` and are validated in CI.

## Per-card LLM flavor

`python backend/card_flavor.py lore` caches MTG Wiki intros (context only); `submit --yes` sends one Claude Haiku 5.5 batch (titles, prose, DM tactics; run without `--yes` for the cost estimate); `collect` validates and stores results in `data/flavor/cards.json`.
Credentials via `ant auth login` or `ANTHROPIC_API_KEY`; needs `pip install anthropic`. Rebuild with `python main.py --all` to apply.

## Deployment

A GitHub Actions workflow builds the data weekly and publishes `site/` to GitHub Pages. In the repository settings, set Pages source to "GitHub Actions".

## Going to a custom domain / enabling ads

1. Add a `CNAME` file for the domain (in `site/`).
2. Change the absolute URLs in `site/sitemap.xml` and `site/robots.txt`.
3. Copy `site/ads.txt.template` to `site/ads.txt` with the real publisher id.
4. Set `adsenseClient` and `adSlots` in `site/js/site-config.js`. With `adsenseClient` empty, no Google script is loaded and ad slots stay hidden.
5. Configure the consent message under Privacy & messaging in AdSense. Consent is handled by Google's own CMP; the site has no custom banner.

## Legal notes

- MTG Creatures is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards. Portions of the materials used are property of Wizards of the Coast. ©Wizards of the Coast LLC.
- Card data and images are provided by Scryfall and follow the Scryfall data guidelines; the site is not produced or endorsed by Scryfall.
- This work includes material from the System Reference Document 5.1 by Wizards of the Coast LLC, licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/legalcode). Text has been adapted.
- Source code is MIT licensed (see `LICENSE`); the licence does not cover card data, names or images.
- Stat-block layout based on statblock5e by Valloric (MIT); icons from Lucide (ISC).
