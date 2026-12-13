"""Prompt terminology aids; translations require independent native/legal review."""
GLOSSARY = {
    'Ayurveda Aahara': {'hi':'आयुर्वेद आहार', 'mr':'आयुर्वेद आहार'},
    'geographical indication': {'hi':'भौगोलिक संकेत', 'mr':'भौगोलिक निर्देशांक'},
    'trade mark': {'hi':'व्यापार चिह्न', 'mr':'व्यापार चिन्ह'},
    'plant variety': {'hi':'पौध किस्म', 'mr':'वनस्पती वाण'},
    'health supplement': {'hi':'स्वास्थ्य पूरक', 'mr':'आरोग्य पूरक'},
    'patent right': {'hi':'पेटेंट अधिकार', 'mr':'पेटंट हक्क'},
    'provisional classification': {'hi':'प्रारंभिक वर्गीकरण', 'mr':'प्राथमिक वर्गीकरण'},
    'prior approval': {'hi':'पूर्व अनुमति', 'mr':'पूर्व परवानगी'},
    'traditional knowledge': {'hi':'पारंपरिक ज्ञान', 'mr':'पारंपरिक ज्ञान'},
    'access and benefit sharing': {'hi':'पहुँच और लाभ साझाकरण', 'mr':'प्रवेश आणि लाभ वाटप'},
    'not established': {'hi':'स्थापित नहीं हुआ है', 'mr':'सिद्ध झालेले नाही'},
}


def glossary_instruction(language):
    return '; '.join(f'{term}: {values[language]}' for term, values in GLOSSARY.items()) if language in ('hi','mr') else ''
