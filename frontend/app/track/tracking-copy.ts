import type {Locale} from '@/lib/i18n';
import {langIndex} from '@/lib/citizen-copy';

const labels = {
  lookup: ['Track my complaint','मेरी शिकायत की स्थिति देखें','माझ्या तक्रारीची स्थिती पाहा'],
  referenceHelp: ['Use the NIV- reference and private code on the receipt you received after confirming your complaint.','शिकायत की पुष्टि के बाद मिली रसीद से NIV- क्रमांक और निजी कोड भरें।','तक्रारीची पुष्टी केल्यावर मिळालेल्या पावतीवरील NIV- क्रमांक आणि खाजगी कोड भरा.'],
  offline: ['You are offline. Reconnect to check the latest update or send a response.','आप ऑफलाइन हैं। नई स्थिति देखने या जवाब भेजने के लिए इंटरनेट से जुड़ें।','तुम्ही ऑफलाइन आहात. नवीन स्थिती पाहण्यासाठी किंवा उत्तर पाठवण्यासाठी इंटरनेट जोडा.'],
  invalidRef: ['Check the reference on your receipt. It starts with NIV- followed by ten letters or numbers.','रसीद पर क्रमांक जाँचें। NIV- के बाद दस अक्षर या अंक होते हैं।','पावतीवरील क्रमांक तपासा. NIV- नंतर दहा अक्षरे किंवा अंक असतात.'],
  noToken: ['Enter the private tracking code from the same receipt.','उसी रसीद का निजी ट्रैकिंग कोड भरें।','त्याच पावतीवरील खाजगी ट्रॅकिंग कोड भरा.'],
  loading: ['Looking up your complaint…','आपकी शिकायत खोजी जा रही है…','तुमची तक्रार शोधत आहोत…'],
  category: ['Complaint type','शिकायत का प्रकार','तक्रारीचा प्रकार'],
  summary: ['Complaint summary','शिकायत का विवरण','तक्रारीचा तपशील'],
  submitted: ['Submitted on','भेजने की तारीख','सादर केल्याची तारीख'],
  timeline: ['Your complaint timeline','आपकी शिकायत का क्रम','तुमच्या तक्रारीचा प्रवास'],
  recorded: ['Recorded','दर्ज हुआ','नोंद झाली'],
  current: ['Current status','वर्तमान स्थिति','सध्याची स्थिती'],
  upcoming: ['Next step','अगला कदम','पुढील टप्पा'],
  verify: ['Has your problem been fixed?','क्या आपकी समस्या हल हो गई है?','तुमची समस्या सुटली आहे का?'],
  assertion: ['The officer has reported the work complete. Check the problem yourself before replying.','अधिकारी ने काम पूरा होने की सूचना दी है। जवाब देने से पहले खुद स्थिति जाँचें।','अधिकाऱ्याने काम पूर्ण झाल्याची नोंद केली आहे. उत्तर देण्यापूर्वी स्वतः स्थिती तपासा.'],
  fixed: ['Yes, my problem is fixed','हाँ, मेरी समस्या हल हो गई है','होय, माझी समस्या सुटली आहे'],
  unresolved: ['No, my problem is still unresolved','नहीं, मेरी समस्या अभी भी बनी हुई है','नाही, माझी समस्या अजून सुटलेली नाही'],
  dispute: ['Report that the problem is still unresolved','बताएं कि समस्या अभी भी बनी हुई है','समस्या अजून सुटलेली नाही हे कळवा'],
  review: ['Check your response','अपना जवाब जाँचें','तुमचे उत्तर तपासा'],
  yesInfo: ['You are confirming the repair. The service will check the closure rules before updating your complaint.','आप मरम्मत की पुष्टि कर रहे हैं। स्थिति बदलने से पहले सेवा शिकायत बंद करने के नियम जाँचेगी।','तुम्ही दुरुस्तीची पुष्टी करत आहात. स्थिती बदलण्यापूर्वी सेवा तक्रार बंद करण्याचे नियम तपासेल.'],
  noInfo: ['You are reporting that the problem continues. If accepted, your complaint reopens for follow-up under the same reference.','आप बता रहे हैं कि समस्या बनी हुई है। जवाब स्वीकार होने पर इसी क्रमांक से शिकायत आगे की कार्रवाई के लिए फिर खुलेगी।','समस्या कायम असल्याचे तुम्ही कळवत आहात. उत्तर स्वीकारल्यावर पुढील कारवाईसाठी तक्रार याच क्रमांकाने पुन्हा उघडेल.'],
  send: ['Confirm my response','मेरा जवाब भेजें','माझे उत्तर पाठवा'],
  cancel: ['Cancel','रद्द करें','रद्द करा'],
  sending: ['Sending your response…','आपका जवाब भेजा जा रहा है…','तुमचे उत्तर पाठवत आहोत…'],
  refresh: ['Check the latest status','नई स्थिति देखें','नवीन स्थिती पाहा'],
  uncertain: ['Check the latest status before responding again.','दोबारा जवाब देने से पहले नई स्थिति देखें।','पुन्हा उत्तर देण्यापूर्वी नवीन स्थिती पाहा.'],
  stale: ['Your response was recorded. Refresh to load the latest timeline.','आपका जवाब दर्ज हुआ। नई समयरेखा देखने के लिए स्थिति फिर देखें।','तुमचे उत्तर नोंदले गेले. नवीन घटनाक्रम पाहण्यासाठी स्थिती पुन्हा तपासा.'],
  unknown: ['Status update','स्थिति का अपडेट','स्थितीची नोंद'],
} as const;
export function trackingText(locale:Locale) {
  return (key:keyof typeof labels) => labels[key][langIndex[locale]];
}
