from pathlib import Path
from html.parser import HTMLParser
import pytest

class Structure(HTMLParser):
    def __init__(self):
        super().__init__(); self.tags = []
    def handle_starttag(self, tag, attrs): self.tags.append(tag)

@pytest.mark.parametrize('name', ['index', 'services', 'approach', 'team', 'contact', '404'])
def test_pages_have_title_main_and_viewport(name):
    html = (Path('site') / f'{name}.html').read_text()
    parser = Structure(); parser.feed(html)
    assert 'title' in parser.tags and 'main' in parser.tags
    assert 'name="viewport"' in html

def test_contact_form_and_service_filter_contracts():
    contact = Path('site/contact.html').read_text()
    services = Path('site/services.html').read_text()
    js = Path('site/script.js').read_text()
    assert 'data-contact-form' in contact and 'type="email"' in contact and 'required' in contact
    assert 'checkValidity()' in js and 'event.preventDefault()' in js
    assert 'data-filter=' in services and 'data-category=' in services
    assert 'card.dataset.category' in js
