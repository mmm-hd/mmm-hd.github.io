import glob
import os
import subprocess
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

VALID_BIB = """\
@article{valid2026,
  title = {Valid {$\\ell$} Paper on R\\&D & 50% of "x < y"},
  author = {M{\\"u}ller, A.},
  journal = {Constan\\c ta \\dots},
  year = {2026},
  doi = {10.1000/a_b}
}
"""


def run_doit(tmp_path, source):
    """Run the real dodo.py with the real templates, but write to a temporary directory."""
    return subprocess.run(
        [sys.executable, '-m', 'doit', 'run', '--db-file', str(tmp_path / 'doit.db'),
         f'source={source}', f'output={tmp_path / "build"}'],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def build_page(tmp_path, text, bib=None, name='page.md'):
    """Build a single page. Returns the doit result and the HTML (None if not written)."""
    page = tmp_path / 'md' / name
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(text, encoding='utf-8')
    if bib is not None:
        (page.parent / 'publications.bib').write_text(bib, encoding='utf-8')

    result = run_doit(tmp_path, tmp_path / 'md')
    html_path = tmp_path / 'build' / name.replace('.md', '.html')
    html = html_path.read_text(encoding='utf-8') if html_path.exists() else None
    return result, html


def test_site_builds(tmp_path):
    """The content of the repository builds without errors, and assets are copied."""
    result = run_doit(tmp_path, 'md')
    assert result.returncode == 0, result.stdout

    pages = glob.glob(os.path.join(ROOT, 'md', '**', '*.md'), recursive=True)
    built = glob.glob(str(tmp_path / 'build' / '**' / '*.html'), recursive=True)
    assert len(built) == len(pages)
    assert (tmp_path / 'build' / 'assets' / 'base.css').exists()

    for path in built:
        with open(path, encoding='utf-8') as f:
            html = f.read()
        assert '<title> &mdash;' not in html, path
        assert html.count('aria-current=') == 1, path

    publications = (tmp_path / 'build' / 'publications.html').read_text(encoding='utf-8')
    assert '\\' not in publications


def test_publications(tmp_path):
    result, html = build_page(
        tmp_path, '---\ntitle: Pubs\nbibtex: publications.bib\n---\n## Papers\n[PUBL]\n', VALID_BIB)
    assert result.returncode == 0, result.stdout
    assert 'Müller, A.' in html
    assert 'Valid ℓ Paper on R&amp;D &amp; 50% of &#34;x &lt; y&#34;' in html
    assert 'Constanţa …' in html
    assert 'https://doi.org/10.1000/a_b' in html


def test_contact(tmp_path):
    result, html = build_page(
        tmp_path, '---\ntitle: T\nemail: test@example.com\n---\n## Contact\n[CONTACT]\n',
        name='team/test/index.md')
    assert result.returncode == 0, result.stdout
    assert 'data-user="test"' in html
    assert 'data-domain="example.com"' in html
    assert 'href="../../assets/style.css"' in html


def test_html_escaping(tmp_path):
    result, html = build_page(
        tmp_path, '---\ntitle: R&D <b>\ntoc: true\n---\n## Type `List<int>`\n\nSome *text*\n')
    assert result.returncode == 0, result.stdout
    assert '<h1>R&amp;D &lt;b&gt;</h1>' in html
    assert '>Type List&lt;int&gt;</a>' in html
    assert '<em>text</em>' in html


def test_escapes_in_inline_math(tmp_path):
    result, html = build_page(
        tmp_path, '---\ntitle: T\n---\nThe set $\\{a\\_b\\}$, code `$x$` and \\*no emphasis\\*\n')
    assert result.returncode == 0, result.stdout
    assert '&#x0007B;' in html and '&#x0005F;' in html and '&#x0007D;' in html
    assert '<code>$x$</code> and *no emphasis*' in html


def test_macros_can_be_disabled(tmp_path):
    result, html = build_page(tmp_path, '---\ntitle: T\nrender_macros: false\n---\nUse [PUBL] here\n')
    assert result.returncode == 0, result.stdout
    assert 'Use [PUBL] here' in html


def test_hidden_files_are_skipped(tmp_path):
    (tmp_path / 'md').mkdir()
    os.symlink('user@host.1234', tmp_path / 'md' / '.#page.md')
    result, html = build_page(tmp_path, '---\ntitle: T\n---\nText\n')
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize('text, bib, message', [
    ('---\nbibtex: publications.bib\n---\n[PUBL]\n', None, 'publications.bib'),
    ('---\ntitle: T\n---\n[PUBL]\n', None, "no 'bibtex' file is specified"),
    ('---\ntitle: T\nemail: a@b.de\n---\nText\n[CONTACT]\n', None, 'need blank lines'),
    ('---\ntitle: T\nlayout: missing\n---\nText\n', None, 'missing.tmpl'),
    ('---\ntitle: a: b\n---\nText\n', None, 'page.md: invalid front matter'),
    ('---\ntitle: T\n---\nThe energy $$E = mc^2$$ is known.\n', None, 'needs blank lines'),
    ('---\nbibtex: publications.bib\n---\n[PUBL]\n',
     VALID_BIB + '@article{broken2026,\n  title = {No closing brace,\n  year = {2026}\n}\n', 'broken2026'),
    ('---\nbibtex: publications.bib\n---\n[PUBL]\n',
     '@article{noyear,\n  title = {T},\n  author = {A}\n}\n', "'noyear' has no 'year'"),
    ('---\nemail: a [at] b.de\n---\n[CONTACT]\n', None, 'not of the form user@domain'),
    ('---\nbibtex: publications.bib\n---\n[PUBL]\n',
     VALID_BIB.replace('10.1000/a_b', 'https://arxiv.org/abs/2401.01234'), "must start with '10.'"),
])
def test_errors_fail_the_build(tmp_path, text, bib, message):
    result, html = build_page(tmp_path, text, bib)
    assert result.returncode != 0, result.stdout
    assert message in result.stdout
    assert html is None
