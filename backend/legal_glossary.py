"""Prompt terminology aids; translations require independent native/legal review."""
GLOSSARY = {
    'Ayurveda Aahara': {'hi':'आयुर्वेद आहार', 'mr':'आयुर्वेद आहार'},
    'geographical indication': {'hi':'भौगोलिक संकेत', 'mr':'भौगोलिक निर्देशांक'},
    'trade mark': {'hi':'व्यापार चिह्न', 'mr':'व्यापार चिन्ह'},
    'plant variety': {'hi':'पौध किस्म', 'mr':'वनस्पती वाण'},
    'health supplement': {'hi':'स्वास्थ्य पूरक', 'mr':'आरोग्य पूरक'},
    'patent right': {'hi':'पेटेंट अधिकार', 'mr':'पेटंट हक्क'},
    'provisional classification': {'hi':'प्रारंभिक वर्गीकरण', 'mr':'प्राथमिक वर्गीकरण'},
    'duration of use': {'hi':'इस्तेमाल की अवधि', 'mr':'वापराचा कालावधी'},
    'shelf life': {'hi':'भंडारण अवधि', 'mr':'साठवण कालावधी'},
    'target consumer group': {'hi':'जिन उपभोक्ताओं के लिए उत्पाद बनाया गया है', 'mr':'ज्या ग्राहकांसाठी उत्पादन तयार केले आहे तो गट'},
    'prior approval': {'hi':'पूर्व अनुमति', 'mr':'पूर्व परवानगी'},
    'traditional knowledge': {'hi':'पारंपरिक ज्ञान', 'mr':'पारंपरिक ज्ञान'},
    'access and benefit sharing': {'hi':'पहुँच और लाभ साझाकरण', 'mr':'प्रवेश आणि लाभ वाटप'},
    'not established': {'hi':'स्थापित नहीं हुआ है', 'mr':'सिद्ध झालेले नाही'},
}


# Formal names must survive normalization. Other glossary entries are translation aids.
FORMAL_NAMES = frozenset({'Ayurveda Aahara'})


def source_terms(question):
    """Constrain translation to terms present, including inflected Marathi nouns."""
    import re
    terms = []
    for english, translations in GLOSSARY.items():
        for term in set(translations.values()):
            pattern = r'(?<![\u0900-\u097f])' + re.escape(term) + r'(?:ाच्या|ाचा|ाचे|ाची|ावर|ासाठी|ाला|ात|ांवर)?(?![\u0900-\u097f])'
            if re.search(pattern,question):
                terms.append(english)
                break
    return terms


def glossary_instruction(language):
    return '; '.join(f'{term}: {values[language]}' for term, values in GLOSSARY.items()) if language in ('hi','mr') else ''
