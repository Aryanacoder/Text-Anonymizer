# Build your own version

You can change Text Anonymizer in two ways without touching its code:

- a **profile** decides *what* is found and what stays visible: your document types, your
  own company, your ID formats;
- a **brand** decides how the app *looks*: name, logo, colours, texts and languages.

Both are plain files that you keep in your own repository. When Text Anonymizer is updated,
you update the package and your files stay the same.

`examples/acme/` is a complete example: an invented clinic chain called "Acme Health"
masks patient letters before an AI assistant reads them.

```bash
PYTHONPATH=examples/acme \
TEXTANON_PROFILE=acme_profile \
TEXTANON_BRAND_DIR=examples/acme/brand \
textanon serve
```

![A custom brand and profile](screenshots/16-custom-brand.png)

---

## Profiles: what to find

`TEXTANON_PROFILE` is a comma-separated list. The `general` profile is always loaded first.
Each profile you add extends the ones before it.

| Value | What it adds |
|---|---|
| `general` (default) | people, companies and organisations, addresses, phone / fax, e-mail, ages |
| `maritime` | ships, hull numbers (`S.NO. 1234`, `第1234番船`), IMO numbers, shipyards (`尾道812`). Classification societies stay visible |
| `your.module` | any importable Python module that has a `PROFILE` dict |

A profile pack is a dict, and every key is optional:

```python
# mycompany/anon_profile.py
PROFILE = {
    "base": "maritime",          # load another pack first (optional)
    "context": "The documents belong to Acme, a maker of pumps; they are shared with partners after masking.",
    "owner": "Acme: Acme Corporation, ACME, アクメ",       # your own organisation: stays visible
    "types": {                                             # more things for the model to find
        "project": "internal project code names (\"Blue Falcon\")",
    },
    "patterns": [("id", r"\b(EMP-\d{5})\b")],              # found by form: group 1 is hidden
    "keep": ["ISO 9001", "JIS B 8302"],                    # always visible
    "keep_desc": ["standards (ISO, JIS)"],                 # told to the model: do NOT return these
    "roles": ["plant manager", "工場長"],                   # role words, not names
    "prefixes": ["Eng"],                                   # titles stripped from names ("Eng. Sato")
    "not_names": ["貴社"],                                 # words before 様/殿 that are not names
    "file_hint": "file names often carry the customer and project (\"Acme_BlueFalcon_2024\"); report those too.",
    "extra": [my_finder],                                  # a function text -> [(text, type)]
}
```

- **`types`**: each key becomes a type. The model is told to look for it, the review app
  shows it as a chip, and the labels in the output use it (`[PROJECT 1]`).
- **`owner`**: the first name before `:` is shown as "kept" in the app. Every form of the
  name stays visible, including branches ("Acme Corporation 東京支店"). A *person* who
  happens to have the same name is still hidden.
- **`patterns`**: use these for things with a fixed form (IDs, account numbers). They are
  faster and more certain than the model.
- `TEXTANON_CONTEXT`, `TEXTANON_OWNER` and `TEXTANON_KEEP` override or extend the profile
  without a code change.

To check what a profile does:

```bash
TEXTANON_PROFILE=maritime textanon check       # lists the types, then masks one test sentence
```

```python
from textanon import profiles, detect
profiles.use("maritime,mycompany.anon_profile")
print(detect.system_prompt())                  # exactly what the model is told
```

---

## Brands: how it looks

`TEXTANON_BRAND_DIR` is a folder. A file there replaces the built-in file of the same name
(`textanon/web/brand/`); anything you leave out comes from the built-in brand.

```
my-brand/
├── brand.json      name, logo, languages, texts
├── brand.css       colours (loaded after the built-in style)
└── my-logo.svg     any file you refer to; served at /brand/<file>
```

`brand.json`:

```json
{
  "name": "Acme Redact",
  "logo": "brand/my-logo.svg",
  "favicon": "brand/my-logo.svg",
  "default_lang": "ja",
  "languages": ["ja", "en"],
  "how": false,
  "i18n": {
    "ja": { "tagline": "アクメ · 文書の匿名化", "keeps": "（日付・型式・アクメは残します）", "t_project": "プロジェクト名" },
    "en": { "tagline": "Acme · document anonymizer", "keeps": "(dates, model codes and Acme stay)", "t_project": "Projects" }
  }
}
```

- `i18n` replaces any text in the app. The keys are in `textanon/web/app.js` (`T.en`,
  `T.ja`). For your own types, add `t_<type>`.
- `languages` is `["en", "ja"]`, `["ja", "en"]` or just one of them. With one entry the
  language switch is hidden.
- `how: false` hides the "Upload, Review, Export" strip on the home page.

`brand.css` only needs to change the colour tokens:

```css
:root { --brand: #0f766e; --brand-hover: #115e59; --brand-soft: #e6f4f2; }
:root[data-theme="dark"] { --brand: #2dd4bf; --brand-hover: #5eead4; --brand-soft: #0d2b28; --on-brand: #04201d; }
.project { --c: #b45309; }          /* chip and box colour of your own type */
```

`GET /api/brand` returns the merged brand together with the active profile. Use it to check
what the app will show.

---

## Keeping your version up to date

A version for one customer can be a small repository:

```
acme-anonymizer/
├── acme_anon/
│   ├── __init__.py
│   └── profile.py          PROFILE = {...}
├── brand/                  brand.json, logo, brand.css
├── deploy/env.sh           export TEXTANON_PROFILE=acme_anon.profile TEXTANON_BRAND_DIR=...
└── pyproject.toml          dependencies = ["text-anonymizer @ git+https://github.com/Aryanacoder/text-anonymizer@v1.0.0"]
```

Pin a tag, and move to a newer tag when you are ready.

## Attribution

Text Anonymizer is free to use, change and sell under its [license](../LICENSE). One
condition applies to **commercial** use (a product, a hosted service, a rebranded version,
or paid work for others): show your users this line

> Built on Text Anonymizer by Aryanacoder — https://github.com/Aryanacoder/text-anonymizer

The app does this for you. When a custom brand is active, the footer of the home page shows
the line and links to the repository. If you remove it there, put it in your about page or
your documentation instead.
