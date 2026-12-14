import type { AnswerLanguage } from '@/types';

export const languageOptions: { value: AnswerLanguage; label: string }[] = [
  { value: 'auto', label: 'Auto (match input)' }, { value: 'en', label: 'English' }, { value: 'hi', label: 'हिन्दी' }, { value: 'hi-Latn', label: 'Hinglish' }, { value: 'mr', label: 'मराठी' },
];
export function savedLanguage(value: unknown): AnswerLanguage {
  return typeof value === 'string' && languageOptions.some(option => option.value === value) ? value as AnswerLanguage : 'auto';
}
const formCopy: Record<string, Record<string, string>> = {
  hi: {
    'IPShakti has a question': 'IPShakti का एक प्रश्न है', 'Share a few product details to continue your answer.': 'उत्तर जारी रखने के लिए उत्पाद की थोड़ी जानकारी दें।',
    'Intended use': 'उपयोग का उद्देश्य', 'Select intended use': 'उपयोग चुनें', 'Medicine / therapeutic use': 'औषधि / उपचार हेतु', 'Food / nutritional use': 'खाद्य / पोषण हेतु', 'Cosmetic / personal care': 'सौंदर्य / व्यक्तिगत देखभाल', 'Research only': 'केवल अनुसंधान',
    'Formulation basis': 'निर्माण-सूत्र का आधार', 'Not sure yet': 'अभी निश्चित नहीं', 'Unchanged authoritative formulation': 'प्रामाणिक ग्रंथ का अपरिवर्तित सूत्र', 'Modified formula / combination': 'संशोधित सूत्र / संयोजन', 'New formulation': 'नया सूत्र', 'Purified botanical fraction': 'शोधित वनस्पति अंश',
    'Disease prevention or treatment claims?': 'रोग की रोकथाम या उपचार के दावे?', 'Yes': 'हाँ', 'No': 'नहीं', 'Continue': 'जारी रखें', 'Keep confidential details private.': 'गोपनीय जानकारी साझा न करें।',
  },
  mr: {
    'IPShakti has a question': 'IPShakti ला एक प्रश्न आहे', 'Share a few product details to continue your answer.': 'उत्तर पुढे नेण्यासाठी उत्पादनाची थोडी माहिती द्या.',
    'Intended use': 'वापराचा उद्देश', 'Select intended use': 'वापर निवडा', 'Medicine / therapeutic use': 'औषध / उपचारासाठी', 'Food / nutritional use': 'अन्न / पोषणासाठी', 'Cosmetic / personal care': 'सौंदर्यप्रसाधन / वैयक्तिक निगा', 'Research only': 'केवळ संशोधन',
    'Formulation basis': 'औषधी सूत्राचा आधार', 'Not sure yet': 'अद्याप निश्चित नाही', 'Unchanged authoritative formulation': 'प्रमाणित ग्रंथातील अपरिवर्तित सूत्र', 'Modified formula / combination': 'बदललेले सूत्र / संयोजन', 'New formulation': 'नवीन सूत्र', 'Purified botanical fraction': 'शुद्ध केलेला वनस्पती अंश',
    'Disease prevention or treatment claims?': 'रोगप्रतिबंध किंवा उपचाराचे दावे?', 'Yes': 'होय', 'No': 'नाही', 'Continue': 'पुढे जा', 'Keep confidential details private.': 'गोपनीय माहिती शेअर करू नका.',
  },
};
Object.assign(formCopy.hi, { 'Question': 'सवाल', 'of': '/', 'Back': 'पीछे', 'Next': 'अगला', 'Get answer': 'जवाब पाएँ', 'Not sure': 'पता नहीं', 'Or type your answer': 'या अपना जवाब लिखें', 'Type your answer': 'अपना जवाब लिखें', 'A short answer is enough': 'छोटा जवाब काफी है' });
Object.assign(formCopy.mr, { 'Question': 'प्रश्न', 'of': '/', 'Back': 'मागे', 'Next': 'पुढे', 'Get answer': 'उत्तर मिळवा', 'Not sure': 'माहीत नाही', 'Or type your answer': 'किंवा तुमचे उत्तर लिहा', 'Type your answer': 'तुमचे उत्तर लिहा', 'A short answer is enough': 'थोडक्यात उत्तर पुरेसे आहे' });
formCopy['hi-Latn'] = { 'IPShakti has a question': 'IPShakti ko thodi jaankari chahiye', 'Share a few product details to continue your answer.': 'Sahi jawab ke liye ye details bata dein.', 'Question': 'Sawaal', 'of': '/', 'Back': 'Peechhe', 'Next': 'Agla', 'Get answer': 'Jawab dekhein', 'Not sure': 'Pata nahi', 'Or type your answer': 'Ya apna jawab likhein', 'Type your answer': 'Apna jawab likhein', 'A short answer is enough': 'Chhota jawab kaafi hai', 'Keep confidential details private.': 'Apni secret formula share na karein.' };
export function languageText(language: string | undefined, text: string) { return formCopy[language ?? 'en']?.[text] ?? text; }
