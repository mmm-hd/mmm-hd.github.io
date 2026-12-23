import os
import re
import markdown
import frontmatter
import bibtexparser
import subprocess

from l2m4m import LaTeX2MathMLExtension
from datetime import datetime, timezone
from bibtexparser.bparser import BibTexParser
from html.parser import HTMLParser
from jinja2 import Environment, FileSystemLoader
from markdown.blockprocessors import BlockProcessor
from pylatexenc.latex2text import LatexNodes2Text
import xml.etree.ElementTree as etree


class MacroBlockProcessor(BlockProcessor):
    """Generic processor to replace a [TAG] with pre-rendered HTML."""
    def __init__(self, parser, tag, html):
        super().__init__(parser)
        self.tag = tag
        self.html = html

    def test(self, parent, block):
        return block.strip() == self.tag

    def run(self, parent, blocks):
        blocks.pop(0) # Remove the [TAG] line
        if self.html:
            # We wrap the HTML in a div to ensure it's valid XML for the parser
            div = etree.SubElement(parent, 'div')
            # Use a placeholder that we will replace later or inject as raw
            # In python-markdown, the easiest way for raw HTML in blocks:
            placeholder = self.parser.md.htmlStash.store(self.html)
            div.text = placeholder


class MacroExtension(markdown.Extension):
    def __init__(self, **kwargs):
        self.config = {
            'pub_html': ['', 'HTML for publications'],
            'contact_html': ['', 'HTML for contact info']
        }
        super().__init__(**kwargs)

    def extendMarkdown(self, md):
        md.parser.blockprocessors.register(
            MacroBlockProcessor(md.parser, '[PUBL]', self.getConfig('pub_html')),
            'publ_macro', 175
        )
        md.parser.blockprocessors.register(
            MacroBlockProcessor(md.parser, '[CONTACT]', self.getConfig('contact_html')),
            'contact_macro', 176
        )


def decode_latex(text):
    """Convert LaTeX accents, commands and simple math to plain Unicode text."""
    # A bare % would start a LaTeX comment, a bare & would become a space
    text = re.sub(r'(?<!\\)([%&])', r'\\\1', text)
    return LatexNodes2Text().latex_to_text(text)


def parse_bibtex(bib_filename):
    with open(bib_filename, 'r', encoding='utf-8') as bib_file:
        bib_text = bib_file.read()

    # By default the parser drops types such as @online and @software
    parser = BibTexParser(ignore_nonstandard_types=False)
    entries = bibtexparser.loads(bib_text, parser=parser).entries

    # The parser skips malformed entries silently, so compare with the source
    source_keys = re.findall(r'^\s*@(?!comment|string|preamble)\w+\s*[{(]\s*([^\s,]*)',
                             bib_text, re.MULTILINE | re.IGNORECASE)
    parsed_keys = [pub['ID'] for pub in entries]
    if len(source_keys) != len(parsed_keys):
        dropped = [key for key in source_keys if key not in parsed_keys]
        raise ValueError(f"{bib_filename}: {len(source_keys)} entries in the file, but only "
                         f"{len(parsed_keys)} could be parsed. Check the braces of: {dropped}")

    for pub in entries:
        for key, value in pub.items():
            # Identifiers and links are not LaTeX text
            if key not in ['ID', 'ENTRYTYPE', 'doi', 'eprint', 'url']:
                value = decode_latex(value)
            # Clean up structural newlines and double spaces
            pub[key] = " ".join(value.split())

        for key in ['author', 'title', 'year']:
            if not pub.get(key):
                raise ValueError(f"{bib_filename}: entry '{pub['ID']}' has no '{key}'")

        if pub.get('doi') and not pub['doi'].startswith('10.'):
            raise ValueError(f"{bib_filename}: entry '{pub['ID']}' has the doi '{pub['doi']}'. "
                             "It must start with '10.' (for arXiv papers, set eprint instead)")

    return sorted(entries, key=lambda pub: pub['year'], reverse=True)


def get_last_modified(filepath):
    """
    Fetch the last git commit date as seconds expired since epoch (UTC.)
    Falls back to the OS-level file modification time if untracked.

    Args:
        filepath (str): Path to the file.
    """
    try:
        # %s returns the UNIX timestamp (seconds since epoch in UTC)
        result = subprocess.run(
            ['git', 'log', '-1', '--format=%cd', '--date=format:%s', '--', filepath],
            capture_output=True, text=True, check=True
        )
        git_timestamp = result.stdout.strip()

        if git_timestamp:
            return datetime.fromtimestamp(int(git_timestamp), tz=timezone.utc)
        else:
            # Command succeeded, but no history exists for this file
            print(f"Warning: '{filepath}' is not tracked by Git. Using OS modified time.")

    except Exception as e:
        # Command failed completely (e.g., Git not installed, or not a repo)
        print(f"Warning: Git check failed for '{filepath}' ({e}). Using OS modified time.")

    # Fallback: Read the file's last-modified date directly from the filesystem
    file_timestamp = os.path.getmtime(filepath)
    return datetime.fromtimestamp(file_timestamp, tz=timezone.utc)


def render_contact_block(metadata, filepath, env, prefix, content):
    """Renders the contact HTML only if the macro is used."""
    if '[CONTACT]' not in content:
        return ""

    if metadata.get('email') and metadata['email'].count('@') != 1:
        raise ValueError(f"{filepath}: email '{metadata['email']}' is not of the form user@domain")

    contact_template = env.get_template('contact.tmpl')
    return contact_template.render(
        role=metadata.get('role'),
        email=metadata.get('email'),
        office=metadata.get('office'),
        phone=metadata.get('phone'),
        orcid=metadata.get('orcid'),
        github=metadata.get('github'),
        scholar=metadata.get('scholar'),
        social=metadata.get('social'),
        PATH_PREFIX=prefix
    )


def render_publications(metadata, filepath, env, base_last_modified, content):
    """Handles BibTeX parsing. A missing or invalid BibTeX file fails the build."""
    bib_filename = metadata.get('bibtex')

    if not bib_filename:
        if '[PUBL]' in content and metadata.get('render_macros', True):
            raise ValueError(f"{filepath}: [PUBL] is used, but no 'bibtex' file is specified")
        return "", [], base_last_modified

    bib_path = os.path.normpath(os.path.join(os.path.dirname(filepath), bib_filename))
    all_pubs = parse_bibtex(bib_path)

    # Update last modified date based on the BibTeX file
    updated_last_modified = max(get_last_modified(bib_path), base_last_modified)

    pub_template = env.get_template('pub_list.tmpl')
    return pub_template.render(publications=all_pubs), all_pubs, updated_last_modified


class UniversalTOCParser(HTMLParser):
    """Extracts h2 and h3 tags with IDs to build a unified Table of Contents."""
    def __init__(self):
        super().__init__()
        self.toc_items = []
        self.current_header = None
        self.current_id = None
        self.current_text = []

    def handle_starttag(self, tag, attrs):
        if tag in ['h2', 'h3']:
            self.current_header = tag
            # Safely extract the id attribute, regardless of order
            for attr, value in attrs:
                if attr == 'id':
                    self.current_id = value
                    break

    def handle_data(self, data):
        # If we are inside a valid header with an ID, collect the text
        if self.current_header and self.current_id:
            self.current_text.append(data)

    def handle_endtag(self, tag):
        # When the header closes, compile the data and reset the state
        if tag == self.current_header and self.current_id:
            text = "".join(self.current_text).strip()
            if text:
                self.toc_items.append({
                    'level': int(tag[1]),
                    'id': self.current_id,
                    'text': text
                })
            
            # Reset for the next header
            self.current_header = None
            self.current_id = None
            self.current_text = []


def extract_toc_data(html_content):
    """Parses HTML strictly and returns a list of dictionaries, NOT HTML strings."""
    parser = UniversalTOCParser()
    parser.feed(str(html_content))  # plain str instead of the Markup passed by Jinja
    
    # Returns a list like: [{'level': 2, 'id': 'intro', 'text': 'Introduction'}, ...]
    return parser.toc_items


def setup_environment(template_dir):
    """Initialize and return the Jinja environment."""
    env = Environment(loader=FileSystemLoader(template_dir),
                      autoescape=True,     # Generated HTML needs "| safe" in the templates
                      trim_blocks=True,    # Removes the first newline after a block
                      lstrip_blocks=True   # Strips tabs and spaces from the start of a line to a block
                      )
    # Register TOC builder as Jinja filter
    env.filters['extract_toc'] = extract_toc_data

    return env


def process_file(filepath, env, source_dir, output_path, site_tz=None):
    # 1. Routing & setup
    page          = os.path.relpath(filepath, source_dir).replace(os.sep, '/')
    path_prefix   = '../' * page.count('/')
    post          = frontmatter.load(filepath)
    context       = post.metadata.copy()
    last_modified = get_last_modified(filepath)

    # 2. Process contact information from YAML block - [CONTACT] keyword
    contact_html = render_contact_block(post.metadata, filepath, env, path_prefix, post.content)

    # 2. Process publications from BibTeX file - [PUBL] keyword
    pub_html, all_pubs, last_modified = render_publications(
        post.metadata, filepath, env, last_modified, post.content
    )
    if all_pubs:
        context['publications'] = all_pubs

    # 3. Convert Markdown
    extensions = ['toc', 'extra', 'codehilite', 'def_list', LaTeX2MathMLExtension()]
    use_macros = post.metadata.get('render_macros', True)
    use_toc    = post.metadata.get('toc', None)

    # TODO: fix default toc options for dependent templates
    layout_choice = post.metadata.get('layout', 'base')

    if use_toc is None:
        use_toc = True if layout_choice == 'profile' else False
        
    if use_macros:
        extensions.append(MacroExtension(pub_html=pub_html, contact_html=contact_html))
    else:
        # Skip the extension; [PUBL] and [CONTACT] remain as raw text
        print(f"Info: macros disabled for {filepath}")

    md = markdown.Markdown(extensions=extensions)
    # Convert inline math before Markdown handles backslash escapes (priority 180), which
    # would break \{ and \_ in formulas, but after code spans (190). l2m4m registers it at 170.
    md.inlinePatterns.register(md.inlinePatterns['latex-inline'], 'latex-inline', 185)
    html_content = md.convert(post.content)

    if use_macros and ('[PUBL]' in html_content or '[CONTACT]' in html_content):
        raise ValueError(f"{filepath}: [PUBL] and [CONTACT] need blank lines around them")

    # Markdown marks its internal placeholders with this character. The math extension
    # leaves them behind if $$...$$ is not a paragraph of its own.
    if '\u0002' in html_content:
        raise ValueError(f"{filepath}: $$...$$ needs blank lines around it")

    # 4. Prepare base template context
    context.update({
        'content': html_content,
        'toc': use_toc,
        'PATH_PREFIX': path_prefix,
        'BUILD_DATE': last_modified.astimezone(site_tz).strftime("%B %d, %Y"),
        'IS_HOME': page == 'index.md',
        'IS_PROJECTS': 'projects.md' in page,
        'IS_TEACHING': 'teaching.md' in page,
        'IS_TEAM': 'team.md' in page or 'team/' in page,
        'IS_PUBLICATIONS': 'publications.md' in page,
    })

    # 5. Render template
    template = env.get_template(f"{layout_choice}.tmpl")
    final_html = template.render(**context)

    # 6. Save output as html
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(final_html)

    print(f"Built: {output_path}")
