from backend.quote_spans import source_spans


def test_short_list_keeps_shared_conditions_with_each_branch():
    text=('Subject to the listed exceptions, an applicant can choose '
          '(i) electronic delivery for a domestic address; (ii) postal delivery elsewhere.')
    assert source_spans(text)==[text]


def test_long_list_still_respects_limit_and_retains_all_qualifiers():
    text='All conditions apply; '+ ' '.join(f'({i}) alternative number {i};' for i in range(150))
    parts=source_spans(text)
    assert all(len(p)<=1400 and p in text for p in parts)
    assert ''.join(''.join(p.split()) for p in parts)==''.join(text.split())
