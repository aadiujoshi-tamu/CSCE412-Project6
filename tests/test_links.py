from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote

class Links(HTMLParser):
    def __init__(self): super().__init__(); self.references = []
    def handle_starttag(self, tag, attrs):
        self.references.extend(v for k,v in attrs if k in ('href', 'src') and v)

def test_all_local_page_links_and_assets_exist():
    root = Path('site').resolve()
    for page in root.glob('*.html'):
        parser = Links(); parser.feed(page.read_text())
        for reference in parser.references:
            url = urlsplit(reference)
            if url.scheme or url.netloc or not url.path: continue
            target = (root / unquote(url.path).lstrip('/') if url.path.startswith('/') else page.parent / unquote(url.path)).resolve()
            assert target.is_relative_to(root) and target.is_file(), (page.name, reference)
