import os
import frontmatter
from build import setup_environment, process_file
from doit import get_var
from zoneinfo import ZoneInfo

# Show the warnings of build.py
DOIT_CONFIG = {'verbosity': 2}

# get_var(key, default_value)
SOURCE_DIR = get_var('source', 'md')
OUTPUT_DIR = get_var('output', 'build')
LAYOUT_DIR = get_var('layout', 'layout')

# Define canonical site timezone
SITE_TZ = ZoneInfo("Europe/Berlin")

# Templates that affect the entire website
COMMON_TEMPLATES = ['navbar.tmpl', 'footer.tmpl', 'contact.tmpl', 'macros.tmpl', 'pub_list.tmpl']

EXTENDS = {'publications.tmpl': 'base.tmpl',
           'profile.tmpl': 'base.tmpl'}


def task_html():
    """Compile Markdown files to HTML."""

    env = setup_environment(LAYOUT_DIR)

    for root, dirs, files in os.walk(SOURCE_DIR):
        for file in files:
            # Skip hidden files, e.g. Emacs lock files (.#index.md)
            if file.endswith('.md') and not file.startswith('.'):
                md_path   = os.path.join(root, file)
                rel_path  = os.path.relpath(md_path, SOURCE_DIR)
                html_path = os.path.join(OUTPUT_DIR, rel_path.replace('.md', '.html'))

                # Retrieve used layout (template) from markdown file
                try:
                    post = frontmatter.load(md_path)
                    layout_choice = post.get('layout', 'base')
                    bib_filename  = post.get('bibtex')

                    # Resolve the file relative to the current markdown file
                    if bib_filename:
                        md_dir   = os.path.dirname(md_path)
                        bib_path = os.path.normpath(os.path.join(md_dir, bib_filename))
                    else:
                        bib_path = None

                except Exception as e:
                    print(f"Warning: Failed to parse frontmatter for {md_path}")
                    print(f"Error: {e}")

                    layout_choice = 'base'
                    bib_path = None

                # 1. Track the Markdown file and the generator as input
                deps = [md_path, 'build.py']

                # 2. Track the common templates (header, footer)
                for common in COMMON_TEMPLATES:
                    layout_tmpl_path = os.path.join(LAYOUT_DIR, common)
                    deps.append(layout_tmpl_path)
                        
                # 3. Track the used layout template
                layout_tmpl_path = os.path.join(LAYOUT_DIR, f"{layout_choice}.tmpl")
                if layout_tmpl_path not in deps and os.path.exists(layout_tmpl_path):
                    deps.append(layout_tmpl_path)

                # Track dependent templates
                for key in EXTENDS.keys():
                    layout_tmpl_path = os.path.join(LAYOUT_DIR, key)
                    if layout_tmpl_path in deps:
                        deps.append(os.path.join(LAYOUT_DIR, EXTENDS[key]))

                # 4. Track the BibTeX file if one is specified
                if bib_path and os.path.exists(bib_path):
                    deps.append(bib_path)

                yield {
                    'name': md_path,
                    'actions': [(process_file, [md_path, env, SOURCE_DIR, OUTPUT_DIR, SITE_TZ])],
                    'file_dep': deps,
                    'targets': [html_path],
                    'clean': True,
                }
