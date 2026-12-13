"""Local wording for short intake. Option order follows intake.OPTIONS."""
COPY = {
    'hi': {
        'routes': dict(classical='शास्त्रीय औषधि', proprietary='प्रोप्राइटरी औषधि', new_drug='नई दवा',
                       phytopharmaceutical='फाइटोफार्मास्यूटिकल', food='खाद्य पदार्थ', cosmetic='सौंदर्य प्रसाधन', research='शोध'),
        'start': 'जाँच की शुरुआत {} से करें। ',
        'intended_use': ('उत्पाद का मुख्य उपयोग क्या है?', ['दवा','खाद्य पदार्थ','सौंदर्य प्रसाधन','शोध']),
        'therapeutic_claims': ('क्या आप किसी बीमारी के इलाज या रोकथाम का दावा करेंगे?', ['हाँ','नहीं']),
        'formulation_basis': ('मान्य ग्रंथ की विधि से आपकी तैयारी कैसे अलग है?',
            ['सामग्री और विधि वही हैं','सामग्री या विधि बदली है','शुद्ध वनस्पति अंश','नया मिश्रण']),
        'actor': ('जैविक संसाधन कौन प्राप्त कर रहा है?', ['किसान','कंपनी','शोधकर्ता','चिकित्सक']),
        'asset': ('आप क्या सुरक्षित करना चाहते हैं?', ['आविष्कार','ब्रांड','पैकेजिंग','अन्य']),
        'proposed_wording': ('लेबल या विज्ञापन में क्या लिखना चाहते हैं?', []),
        'unknown': 'पता नहीं',
        'ask': 'अपने शब्दों में जवाब दें या कोई विकल्प चुनें। गोपनीय जानकारी न दें।',
        'stop': 'उपलब्ध स्रोतों से निर्णय की पुष्टि नहीं हो सकी। इन बिंदुओं पर किसी विशेषज्ञ से बात करें।',
        'titles': ['उत्पाद का वर्ग','बौद्धिक संपदा','पहुँच और लाभ साझा करना','लेबल और विज्ञापन'],
        'notes': ['उपयोग, सामग्री, विधि और दावों की जाँच करें।','पहले से उपलब्ध जानकारी और स्वामित्व जाँचें।',
                  'संसाधन का मूल, प्राप्ति की तारीख और हस्तांतरण जाँचें।','प्रस्तावित दावे और छपे शब्द अलग से जाँचें।'],
        'disclaimer': 'केवल जानकारी के लिए। यह कानूनी सलाह नहीं है। वर्गीकरण अस्थायी है। सीमित स्रोतों की स्वतंत्र कानूनी समीक्षा नहीं हुई है।',
    },
    'mr': {
        'routes': dict(classical='शास्त्रोक्त औषध', proprietary='प्रोप्रायटरी औषध', new_drug='नवीन औषध',
                       phytopharmaceutical='फायटोफार्मास्युटिकल', food='अन्न', cosmetic='सौंदर्यप्रसाधन', research='संशोधन'),
        'start': 'प्रथम {} हा पर्याय तपासा. ',
        'intended_use': ('उत्पादनाचा मुख्य वापर काय आहे?', ['औषध','अन्न','सौंदर्यप्रसाधन','संशोधन']),
        'therapeutic_claims': ('आजारावर उपचार किंवा प्रतिबंध करण्याचा दावा करणार आहात का?', ['हो','नाही']),
        'formulation_basis': ('मान्य ग्रंथातील कृतीशी तुमच्या कृतीचे काय नाते आहे?',
            ['घटक आणि पद्धत तीच','घटक किंवा पद्धत बदलली','शुद्ध वनस्पती अंश','नवीन मिश्रण']),
        'actor': ('जैविक संसाधन कोण मिळवत आहे?', ['शेतकरी','कंपनी','संशोधक','चिकित्सक']),
        'asset': ('तुम्हाला कशाचे संरक्षण करायचे आहे?', ['शोध','ब्रँड','पॅकेजिंग','इतर']),
        'proposed_wording': ('लेबल किंवा जाहिरातीत काय लिहिणार आहात?', []),
        'unknown': 'माहीत नाही',
        'ask': 'तुमच्या शब्दांत उत्तर द्या किंवा पर्याय निवडा. गोपनीय माहिती देऊ नका.',
        'stop': 'उपलब्ध स्रोतांवरून निर्णयाची खात्री करता आली नाही. या मुद्द्यांवर तज्ज्ञांशी चर्चा करा.',
        'titles': ['उत्पादनाचा वर्ग','बौद्धिक संपदा','प्रवेश आणि लाभवाटप','लेबल आणि जाहिरात'],
        'notes': ['वापर, घटक, पद्धत आणि दावे तपासा.','पूर्वीची माहिती आणि मालकी तपासा.',
                  'संसाधनाचे मूळ, मिळाल्याची तारीख आणि हस्तांतरण तपासा.','प्रस्तावित दावा आणि छापलेला मजकूर स्वतंत्रपणे तपासा.'],
        'disclaimer': 'केवळ माहितीसाठी. हा कायदेशीर सल्ला नाही. वर्गीकरण तात्पुरते आहे. मर्यादित स्रोतांचे स्वतंत्र कायदेशीर परीक्षण झालेले नाही.',
    },
    'hi-Latn': {
        'routes': dict(classical='shaastriya dawa', proprietary='proprietary dawa', new_drug='nayi dawa',
                       phytopharmaceutical='phytopharmaceutical', food='khana', cosmetic='cosmetic', research='research'),
        'start': 'Jaanch ki shuruaat {} se karein. ',
        'intended_use': ('Product ka mukhya istemal kya hai?', ['Dawa','Khana','Cosmetic','Research']),
        'therapeutic_claims': ('Kya aap kisi bimari ke ilaaj ya roktham ka daava karenge?', ['Haan','Nahi']),
        'formulation_basis': ('Maanya kitaab ki recipe se aapki recipe kaise alag hai?',
            ['Samagri aur tareeka wahi','Samagri ya tareeka badla','Shuddh vanaspati ansh','Nayi recipe']),
        'actor': ('Jaivik sansadhan kaun le raha hai?', ['Kisan','Company','Researcher','Chikitsak']),
        'asset': ('Aap kya surakshit karna chahte hain?', ['Aavishkar','Brand','Packaging','Kuch aur']),
        'proposed_wording': ('Label ya vigyapan mein kya likhna chahte hain?', []),
        'unknown': 'Pata nahi',
        'ask': 'Apne shabdon mein jawab dein ya koi vikalp chunein. Gupt jankari na dein.',
        'stop': 'Uplabdh sroton se faisle ki pushti nahi hui. In muddon par kisi visheshagya se baat karein.',
        'titles': ['Product ka varg','Bauddhik sampada','Pahunch aur laabh ka bantwara','Label aur vigyapan'],
        'notes': ['Istemal, samagri, tareeka aur daave jaanchein.','Pehle se maujood jankari aur maalikaana haq jaanchein.',
                  'Srot, milne ki tareekh aur transfer jaanchein.','Daava aur chhapa hua text alag se jaanchein.'],
        'disclaimer': 'Sirf jankari ke liye. Yeh kanooni salaah nahi hai. Varg abhi tay nahi hai. Seemit sroton ki swatantra kanooni jaanch nahi hui hai.',
    },
}


def local_copy(answer, language, plan):
    copy = COPY[language]
    focus = plan['focus']
    answer.language = language
    answer.language_status = 'system_message'
    answer.disclaimer = copy['disclaimer']
    domains = ['product','ip','abs','marketing']
    answer.classification.category = copy['titles'][0]
    answer.classification.rationale = copy['notes'][0]
    for issue in answer.coverage:
        index = domains.index(issue.id.removeprefix('review_'))
        issue.title = copy['titles'][index]
        issue.note = copy['notes'][index]
    answer.message = (answer.clarification_questions[0].question if answer.clarification_questions else
                      copy['notes'][domains.index(focus)] + ' ' + copy['stop'])
    if not answer.clarification_questions and focus == 'product' and plan['route'] in copy['routes']:
        answer.message = copy['start'].format(copy['routes'][plan['route']]) + answer.message
