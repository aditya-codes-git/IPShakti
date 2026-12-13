"""Fixed interface strings still pass through the full semantic translation audit."""
_pairs = {
    'Source-backed orientation for your selected jurisdiction.': (
        'आपके चुने हुए क्षेत्राधिकार के लिए स्रोतों पर आधारित जानकारी।',
        'तुम्ही निवडलेल्या अधिकारक्षेत्रासाठी स्रोतांवर आधारित माहिती.'),
    'Not yet classified': ('अभी वर्गीकरण नहीं हुआ है', 'अद्याप वर्गीकरण झालेले नाही'),
    'Intended use is needed before selecting a product route.': (
        'उत्पाद की श्रेणी चुनने से पहले उसका उद्देश्य जानना ज़रूरी है।',
        'उत्पादनाची श्रेणी निवडण्यापूर्वी त्याचा उद्देश समजणे आवश्यक आहे.'),
    'Verified points address this issue; exhaustive coverage and individual legal applicability are not certified.': (
        'जाँचे गए बिंदु इस सवाल से जुड़े हैं। पूरी जानकारी मिलने या आपके मामले में कानून लागू होने की पुष्टि नहीं हुई है।',
        'पडताळलेले मुद्दे या प्रश्नाशी संबंधित आहेत. माहिती संपूर्ण असल्याची किंवा तुमच्या बाबतीत कायदा लागू असल्याची खात्री दिलेली नाही.'),
    'Citation IDs and quoted passages were checked automatically, followed by a fallible model-assisted support check. Legal interpretation and completeness still require independent review.': (
        'संदर्भों के पहचान क्रमांक और उद्धरणों की स्वचालित जाँच हुई। फिर मॉडल ने जाँचा कि स्रोत कथनों की पुष्टि करते हैं या नहीं। इसमें गलतियाँ हो सकती हैं। कानूनी अर्थ और जानकारी की पूर्णता की स्वतंत्र समीक्षा अभी ज़रूरी है।',
        'संदर्भांचे ओळख क्रमांक आणि उद्धरणे आपोआप तपासली गेली. नंतर मॉडेलने स्रोत विधानांना आधार देतात का ते तपासले. यात चुका होऊ शकतात. कायदेशीर अर्थ आणि माहितीची पूर्णता यांचे स्वतंत्र परीक्षण अजून आवश्यक आहे.'),
    'Information for orientation, not legal advice. Classification is provisional; the indexed sources are limited and have not received independent legal review.': (
        'यह सामान्य जानकारी है, कानूनी सलाह नहीं। वर्गीकरण प्रारंभिक है। सूचीबद्ध स्रोत सीमित हैं और उनकी स्वतंत्र कानूनी समीक्षा नहीं हुई है।',
        'ही सामान्य माहिती आहे, कायदेशीर सल्ला नाही. वर्गीकरण प्राथमिक आहे. सूचीतील स्रोत मर्यादित आहेत आणि त्यांचे स्वतंत्र कायदेशीर परीक्षण झालेले नाही.'),
    'Partial · dated source snapshots': (
        'आंशिक · विशिष्ट तारीखों पर उपलब्ध स्रोतों की प्रतियाँ',
        'अंशतः · विशिष्ट तारखांना उपलब्ध असलेल्या स्रोतांच्या प्रती'),
}

interface_copy = {language: {key: pair[index] for key, pair in _pairs.items()}
                  for index, language in enumerate(('hi', 'mr'))}
