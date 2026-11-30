from pathlib import Path

def test_required_files_exist():
    for name in ('index.html', 'services.html', 'approach.html', 'team.html', 'contact.html', '404.html', 'release.json', 'styles.css', 'script.js'):
        assert (Path('site') / name).is_file(), name
