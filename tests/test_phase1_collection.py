from scripts.collect_phase1 import allowed, digest, html_content, split_text


def test_only_official_https_sources_allowed():
    assert allowed('https://www.ipindia.gov.in/document.pdf')
    assert not allowed('https://ipindia.gov.in.evil.example/document.pdf')
    assert not allowed('http://ipindia.gov.in/document.pdf')
    assert not allowed('https://user:password@localhost/document.pdf')


def test_chunk_windows_preserve_boundaries_and_unicode():
    text = ' '.join(f'word{i} औषधि' for i in range(1000))
    pieces = list(split_text(text))
    assert len(pieces) > 1
    assert all(len(piece) <= 2200 for piece in pieces)
    assert pieces[0].startswith('word0')
    assert pieces[-1].endswith('word999 औषधि')
    assert all(piece in text for piece in pieces)
    assert all(pieces[i][-100:] in pieces[i + 1] for i in range(len(pieces) - 1))


def test_html_discards_navigation_and_keeps_source_links():
    raw = b'<title>Law</title><nav>Wrong global menu</nav><main><nav>Wrong local menu</nav><p>Legal content</p><a href="/act.pdf">Act</a></main>'
    title, text, links = html_content(raw)
    assert title == 'Law' and 'Legal content' in text and 'Wrong' not in text
    assert ('Act', '/act.pdf') in links


def test_hash_changes_when_source_changes():
    assert digest(b'law') != digest(b'law amended')
