## mmm-hd.github.io

### Inner workings
The website has the following components:

* **Content pages**
  * Markdown Files (`md/`): The primary source of content, formatted in Markdown.
  * YAML Frontmatter: Embedded at the top of each Markdown file to store page metadata, 
    including the title, the designated layout template, and specific variables like `photo` or `email`.
  * Static Assets (`assets/`): The repository for raw design components, including images, 
    stylesheets, and JavaScript files.

* **Templates**
  * Jinja2 Templates (`layout/`): The HTML scaffolding for the site. These templates handle 
    recurring structural elements such as navigation bars, footers, and specific block layouts 
    like the publication lists and contact metadata.
  * Content parsing (`python-markdown`): Converts Markdown into HTML, utilizing extensions 
    for tables, syntax highlighting, and custom keyword replacement (e.g., swapping [PUBL] and 
    [CONTACT] with rendered HTML).
  * Citation processing (`bibtexparser`): Parses source `BibTeX` files to generate formatted 
    publication lists to be injected into the templates. LaTeX accents, commands and simple
    math in the entries are converted to plain text with `pylatexenc`.

* **Generator**
  * Task management (`dodo.py`): Handles dependency tracking and incremental builds, 
    ensuring only modified `.md` files and their dependencies are rebuilt. A change to a
    template or to `build.py` rebuilds every page. Also copies `assets/` to `build/assets/`.
  * Generator (`build.py`): The central Python script responsible for assembling the static site.


### Employee pages

Every employee has their own "webspace" as a subdirectory in `team/`.
The base page should be edited in `index.md`. The header consists of a
profile photo, team role, title and text (Markdown) body.

**Page contents** are related to specific tasks in the group, including:

* Focus and specializations
* Completed and on-going projects
* List of publications
* Current and previous teaching
* Supervision of student thesis
* Organisation of current and previous events

**Contact information** includes the following:

* Office room number
* Office phone number
* Email form
* Publication overview, e.g. Orcid (if any)
* Code sharing platform, e.g. Github (if any)

To include publications, add a BibTeX file and write the name in `bibtex`.
The name is relative to the directory containing the Markdown file. The publications 
can then be inserted with the `[PUBL]` keyword. Every entry needs `author`, `title` and `year`.
Write `doi` without `https://doi.org/` (it starts with `10.`); for arXiv papers, set `eprint` to
the arXiv number (e.g. `eprint = {2401.01234}`) instead.

Contact data can also be included in the header (keys `email`, `office`, `phone`, `github`,
`orcid`, `scholar`, `social`.) Write `email` as a plain address (`user@domain`); `scholar` is the
ID after `user=` in the Google Scholar profile link. They are inserted with the `[CONTACT]`
keyword. For example:

```md
---
title: Jane Doe
layout: profile
role: Team Member
photo: assets/images/jane.jpg
bibtex: publications.bib
office: Land of Oz
---
Something about myself...

## Research
Something about my research...

Something about my [cats...](https://http.cat/300)

## Publications
[PUBL]

## Contact
[CONTACT]
```
The keywords need a blank line (or a heading) before them and a blank line after them.
The keywords `[PUBL]` or `[CONTACT]` can be used literally by setting `render_macros: false` in the header.
With `layout: profile`, a table of contents is generated pointing to defined sections; this can be
disabled with `toc: false`. Other layouts need `toc: true` to show one.

> *Note*:  The mail is split into user and domain, so that it cannot be retrieved directly
from html.


### Making changes

Simple changes can be done directly in the Github editor.
For larger changes that affect more people (i.e. more than your personal
space), _pull requests_ are suggested.

https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/about-pull-requests

Unfortunately there is no universal guide for `git`. Suggestions:

* https://git-scm.com/docs/gittutorial (text-oriented)
* https://wizardzines.com/zines/git/ (visual, commercial)
* https://docs.github.com/en/get-started/start-your-journey/hello-world (GitHub specific)

For a basic guide to Markdown, see the following:
* https://www.markdownguide.org/basic-syntax/
* https://www.markdownguide.org/cheat-sheet/


### Extensions

Several extensions are supported (tables, code highlighting, MathML.)
In particular you can write basic LaTeX formulas. For example:

```latex
Here is an inline math equation: $E = mc^2$.

Here is a block math equation:

$$
\frac{d}{dx} e^x = e^x
$$

And here is an alternative notation for a block math equation:

\[
x^n + y^n = z^n
\]
```

Block equations (`$$ ... $$` or `\[ ... \]`) need a blank line before and after them.
Two dollar signs in one paragraph are read as a formula; write `&#36;` for a literal dollar sign.


### Building the site

> **Note**: The `main` branch of this repository contains the sources (Markdown, templates, assets
> and generator), not the generated `html` files. On each push to `main`, the site is tested, built
> and pushed to the `gh-pages` branch. Pull requests are tested and built, but not deployed.
> The below can be used if you want to preview larger changes to the website locally.
 
Requirements: Python 3.9+

First, retrieve or update the repository:
```sh
# Fetch the repository
git clone https://github.com/mmm-hd/mmm-hd.github.io
cd mmm-hd.github.io

# OR, if you already have the repository and want to update
cd mmm-hd.github.io
git pull

# Make sure the needed tools are installed
pip install -r requirements.txt
```

After making your changes in `md/...`, build the HTML files:
```sh
# Build the website into build/
doit

# Browser preview (optional: open a browser in localhost:8080 
# while this command is running)
python -m http.server 8080 -d build
```

The build stops with an error, and nothing is deployed, if for example a BibTeX file is missing or
has a malformed entry, a `doi` does not start with `10.`, or an `email` is not a plain address.

To run the tests (after changes to the templates or the generator):
```sh
pip install -r requirements-dev.txt
python -m pytest
```

Now you can push the changes to the repository:
```sh
# Select the changes, including new files
git add md/ assets/

# Check that the list contains your files, and only those
git status

# Record the changes
git commit

# Push to the repository
git push
```

This is for macOS/Linux where Python and git should be pre-installed.
On Windows, it is easiest to use WSL.

* https://learn.microsoft.com/en-us/windows/wsl/install
