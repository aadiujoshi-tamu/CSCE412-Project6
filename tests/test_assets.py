from pathlib import Path

def test_assets_are_not_empty():
    for name in ('styles.css', 'script.js'):
        assert (Path('site') / name).stat().st_size > 0
