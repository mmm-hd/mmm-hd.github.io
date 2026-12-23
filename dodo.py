import glob
import os
import shutil
import frontmatter
from build import setup_environment, process_file
from doit import get_var
from zoneinfo import ZoneInfo

# verbosity 2: show warnings; continue: report every broken page, not only the first
DOIT_CONFIG = {'verbosity': 2, 'continue': True}

# get_var(key, default_value)
SOURCE_DIR = get_var('source', 'md')
OUTPUT_DIR = get_var('output', 'build')
LAYOUT_DIR = get_var('layout', 'layout')
ASSETS_DIR = 'assets'

# Define canonical site timezone
SITE_TZ = ZoneInfo("Europe/Berlin")


def task_html():
    """Compile Markdown files to HTML."""

    env = setup_environment(LAYOUT_DIR)

    # A full build takes seconds: rebuild every page if a template or the generator changes
    common_deps = sorted(glob.glob(os.path.join(LAYOUT_DIR, '*.tmpl'))) + ['build.py', 'dodo.py']

    # glob skips names starting with a dot, e.g. Emacs lock files (.#index.md)
    for md_path in sorted(glob.glob(os.path.join(SOURCE_DIR, '**', '*.md'), recursive=True)):
        rel_path  = os.path.relpath(md_path, SOURCE_DIR)
        html_path = os.path.join(OUTPUT_DIR, os.path.splitext(rel_path)[0] + '.html')
        deps      = [md_path] + common_deps

        # Track the BibTeX file, relative to the Markdown file. doit fails if it is missing.
        try:
            bib_filename = frontmatter.load(md_path).get('bibtex')
        except Exception as e:
            raise ValueError(f"{md_path}: invalid front matter: {e}") from e
        if bib_filename:
            deps.append(os.path.normpath(os.path.join(os.path.dirname(md_path), bib_filename)))

        yield {
            'name': md_path,
            'actions': [(process_file, [md_path, env, SOURCE_DIR, html_path, SITE_TZ])],
            'file_dep': deps,
            'targets': [html_path],
            'clean': True,
        }


def copy_assets():
    """Replace the assets in the output directory, so that deleted files disappear."""
    target = os.path.join(OUTPUT_DIR, 'assets')
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(ASSETS_DIR, target, ignore=shutil.ignore_patterns('.*'))


def task_assets():
    """Copy stylesheets, scripts, images and PDFs."""
    files = [path for path in sorted(glob.glob(os.path.join(ASSETS_DIR, '**'), recursive=True))
             if os.path.isfile(path)]
    return {
        'actions': [copy_assets],
        'file_dep': files,
        'targets': [os.path.join(OUTPUT_DIR, path) for path in files],
        'clean': True,
    }
