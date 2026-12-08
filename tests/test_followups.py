from backend.followups import is_followup, contextual_question


def test_followups_do_not_capture_new_questions():
    assert is_followup('So now?') and is_followup('आता काय?')
    assert not is_followup('Can I patent my new formulation?')
    assert not is_followup('What next for an unrelated export business?')


def test_context_preserves_whole_question_and_bounds_input():
    previous = 'My tea does not claim to treat disease. What label rules apply?'
    resolved = contextual_question(previous, 'so now?')
    assert previous in resolved and 'so now?' in resolved and 'fresh official evidence' in resolved
    assert contextual_question('x' * 2201, 'so now?') is None


def test_auxiliary_reference_questions_are_not_lost():
    for question in ('how does that tell the authenticity?', 'Can you explain this?',
                     'Why does that matter?', 'How can I verify your answer?'):
        assert is_followup(question)
    assert not is_followup('Can I sell my new product as food?')
    assert not is_followup('What is traditional knowledge and how is it protected?')
