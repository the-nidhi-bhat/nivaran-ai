import {ApiError} from './api';
import type {Locale} from './i18n';

const phrases = {
  question: ['What problem are you facing?', 'आपको क्या समस्या हो रही है?', 'तुम्हाला कोणती समस्या येत आहे?'],
  example: ['For example, “Our village tap has been dry for four days” or “The streetlight near the bus stop is broken.”', 'जैसे, “गाँव के नल में चार दिन से पानी नहीं है” या “बस स्टॉप के पास की बत्ती खराब है।”', 'उदा., “गावच्या नळाला चार दिवस पाणी नाही” किंवा “बस थांब्याजवळचा दिवा बंद आहे.”'],
  proceed: ['Continue', 'आगे बढ़ें', 'पुढे जा'],
  prepare: ['Save draft and continue', 'मसौदा सहेजकर आगे बढ़ें', 'मसुदा जतन करून पुढे जा'],
  reviewHelp: ['Check your words below. You can edit them here before saving the online draft. After saving, the demo supports confirmation only.', 'नीचे अपनी जानकारी जाँचें। ऑनलाइन मसौदा सहेजने से पहले इसे बदल सकते हैं। सहेजने के बाद केवल पुष्टि कर सकते हैं।', 'खाली तुमचे तपशील तपासा. ऑनलाइन मसुदा जतन करण्यापूर्वी तपशील बदला. जतन केल्यावर फक्त पुष्टी करता येते.'],
  routeHelp: ['After you confirm, the service checks the category rules and assigns the case to a demo department or sends it for human review.', 'पुष्टि के बाद सेवा श्रेणी के नियम जाँचती है और शिकायत डेमो विभाग या अधिकारी की समीक्षा के लिए भेजती है।', 'पुष्टीनंतर सेवा वर्गाचे नियम तपासून तक्रार नमुना विभागाकडे किंवा मानवी परीक्षणासाठी पाठवते.'],
  submitted: ['Complaint submitted', 'शिकायत भेज दी गई', 'तक्रार पाठवली'],
  home: ['Return to homepage', 'मुखपृष्ठ पर लौटें', 'मुख्य पानावर जा'],
  copyRef: ['Copy reference', 'क्रमांक कॉपी करें', 'क्रमांक कॉपी करा'],
  copied: ['Reference copied.', 'क्रमांक कॉपी किया गया।', 'क्रमांक कॉपी झाला.'],
  copyManual: ['Select and copy the reference shown above.', 'ऊपर दिया क्रमांक चुनकर कॉपी करें।', 'वर दिलेला क्रमांक निवडून कॉपी करा.'],
  report: ['Report a grievance', 'शिकायत दर्ज करें', 'तक्रार नोंदवा'],
  describe: ['Describe the problem', 'समस्या बताएं', 'समस्या सांगा'],
  review: ['Review your details', 'जानकारी जाँचें', 'तपशील तपासा'],
  submit: ['Confirm and submit', 'पुष्टि करके भेजें', 'पुष्टी करून पाठवा'],
  receipt: ['Submission receipt', 'शिकायत की रसीद', 'तक्रारीची पावती'],
  demo: ['Use sample details only. Leave out names, phone numbers and exact addresses.', 'केवल काल्पनिक जानकारी दें। नाम, फ़ोन नंबर और पूरा पता न लिखें।', 'फक्त नमुन्याची माहिती द्या. नाव, फोन नंबर आणि पूर्ण पत्ता लिहू नका.'],
  voice: ['Voice preview on this device', 'इस डिवाइस पर आवाज़ का पूर्वावलोकन', 'या उपकरणावर आवाज ऐकून पाहा'],
  voiceHelp: ['Record and listen here. To submit, type your description. Recorder controls are in English.', 'यहाँ आवाज़ रिकॉर्ड करें और सुनें। भेजने के लिए विवरण लिखें। रिकॉर्डर के नियंत्रण अंग्रेज़ी में हैं।', 'इथे आवाज रेकॉर्ड करा आणि ऐका. पाठवण्यासाठी तपशील लिहा. रेकॉर्डरची बटणे इंग्रजीत आहेत.'],
  hint: ['What happened? When did it start? Write at least 12 characters.', 'क्या हुआ और कब से? कम से कम 12 अक्षर लिखें।', 'काय घडले आणि कधीपासून? किमान १२ अक्षरे लिहा.'],
  choose: ['Choose the closest match', 'सबसे उपयुक्त विकल्प चुनें', 'सर्वात जवळचा पर्याय निवडा'],
  catHelp: ['Choose the closest match yourself. AI category suggestions are unavailable in this form.', 'सबसे मिलती-जुलती श्रेणी चुनें। इस फ़ॉर्म में AI का सुझाव उपलब्ध नहीं है।', 'सर्वात जवळचा प्रकार निवडा. या फॉर्ममध्ये AI ची सूचना उपलब्ध नाही.'],
  needDescription: ['What happened? Describe the problem in at least 12 characters.', 'क्या हुआ? कम से कम 12 अक्षरों में समस्या बताएं।', 'काय घडले? किमान १२ अक्षरांत समस्या सांगा.'],
  needCategory: ['Which type of problem best matches your complaint? Choose one to continue.', 'आपकी समस्या किस प्रकार की है? आगे बढ़ने के लिए एक श्रेणी चुनें।', 'तुमची समस्या कोणत्या प्रकारची आहे? पुढे जाण्यासाठी एक प्रकार निवडा.'],
  needLocation: ['Where did this happen? Enter your village, area or taluka using at least 2 characters.', 'यह कहाँ हुआ? कम से कम 2 अक्षरों में गाँव, इलाका या तालुका लिखें।', 'हे कुठे घडले? किमान २ अक्षरांत गाव, परिसर किंवा तालुका लिहा.'],
  place: ['Village, area or taluka', 'गाँव, इलाका या तालुका', 'गाव, परिसर किंवा तालुका'],
  helper: ['My helper has my permission to help fill out this form.', 'मैं अपने सहायक को फ़ॉर्म भरने में मदद की अनुमति देता/देती हूँ।', 'हा अर्ज भरण्यास मदत करण्यासाठी माझी परवानगी आहे.'],
  helperInfo: ['The citizen reviews and confirms. Helper consent is recorded only on this screen.', 'नागरिक जाँच और पुष्टि करते हैं। सहमति केवल इस स्क्रीन पर दिखाई जाती है।', 'नागरिक तपासणी आणि पुष्टी करतात. संमती फक्त या स्क्रीनवर दिसते.'],
  next: ['Review draft', 'मसौदा जाँचें', 'मसुदा तपासा'],
  save: ['Save on this device', 'इस डिवाइस पर सहेजें', 'या उपकरणावर जतन करा'],
  protected: ['This category needs private handling. Device saving is disabled.', 'इस श्रेणी में गोपनीयता ज़रूरी है। डिवाइस पर सहेजना बंद है।', 'या प्रकारासाठी गोपनीयता आवश्यक आहे. उपकरणावर जतन करता येत नाही.'],
  validate: ['Enter at least 12 characters, select a category and enter a locality of at least 2 characters.', 'कम से कम 12 अक्षरों का विवरण, एक श्रेणी और कम से कम 2 अक्षरों का इलाका भरें।', 'किमान १२ अक्षरांचा तपशील, एक प्रकार आणि किमान २ अक्षरांचे ठिकाण भरा.'],
  local: ['Setu · Device drafts', 'सेतु · डिवाइस पर मसौदे', 'सेतू · उपकरणावरील मसुदे'],
  localInfo: ['Eligible text drafts stay on this device without encryption. Resume and confirm online to submit.', 'पात्र लिखित मसौदे बिना एन्क्रिप्शन इसी डिवाइस पर रहते हैं। भेजने के लिए ऑनलाइन खोलें और पुष्टि करें।', 'पात्र लिखित मसुदे या उपकरणावर कूटबद्ध न करता राहतात. पाठवण्यासाठी ऑनलाइन उघडा आणि पुष्टी करा.'],
  empty: ['No saved drafts on this device.', 'इस डिवाइस पर कोई मसौदा नहीं है।', 'या उपकरणावर मसुदे नाहीत.'],
  resume: ['Resume draft', 'मसौदा खोलें', 'मसुदा उघडा'],
  saved: ['Draft saved on this device. Submission is still pending.', 'मसौदा इस डिवाइस पर सहेजा गया। भेजना अभी बाकी है।', 'मसुदा या उपकरणावर जतन केला. अजून पाठवायचा आहे.'],
  storage: ['Device storage is unavailable. Check browser settings.', 'डिवाइस स्टोरेज उपलब्ध नहीं है। ब्राउज़र सेटिंग जाँचें।', 'उपकरणावरील संचयन उपलब्ध नाही. ब्राउझरच्या सेटिंग्ज तपासा.'],
  edit: ['Edit details', 'जानकारी बदलें', 'तपशील बदला'],
  confirm: ['I checked the details and agree to submit this demonstration grievance.', 'मैंने विवरण जाँचा है और यह डेमो शिकायत भेजने के लिए सहमत हूँ।', 'मी तपशील तपासले आहेत आणि ही नमुना तक्रार पाठवण्यास सहमत आहे.'],
  token: ['Private tracking token', 'निजी ट्रैकिंग कोड', 'खाजगी ट्रॅकिंग कोड'],
  ref: ['Grievance reference', 'शिकायत क्रमांक', 'तक्रार क्रमांक'],
  keep: ['Keep both values somewhere private. You need both to track your grievance.', 'दोनों जानकारियाँ सुरक्षित रखें। स्थिति देखने के लिए दोनों चाहिए।', 'दोन्ही तपशील खाजगी ठिकाणी ठेवा. स्थिती पाहण्यासाठी दोन्ही आवश्यक आहेत.'],
  wait: ['Please wait…', 'कृपया प्रतीक्षा करें…', 'कृपया थांबा…'],
  offline: ['You are offline. You can save eligible drafts here.', 'आप ऑफ़लाइन हैं। पात्र मसौदे यहाँ सहेज सकते हैं।', 'तुम्ही ऑफलाइन आहात. पात्र मसुदे इथे जतन करू शकता.'],
  cached: ['Showing saved category choices. Submission requires a connection to the demo service.', 'सहेजी गई श्रेणियाँ दिखाई जा रही हैं। भेजने के लिए डेमो सेवा से कनेक्शन चाहिए।', 'जतन केलेले प्रकार दिसत आहेत. पाठवण्यासाठी डेमो सेवेशी जोडणी लागते.'],
  track: ['Track your grievance', 'शिकायत की स्थिति देखें', 'तक्रारीची स्थिती पाहा'],
  lookup: ['Enter the reference and private token from your receipt.', 'अपनी रसीद का क्रमांक और निजी कोड भरें।', 'पावतीवरील क्रमांक आणि खाजगी कोड भरा.'],
  search: ['Check status', 'स्थिति देखें', 'स्थिती पाहा'],
  denied: ['Check both the grievance reference and the private token.', 'शिकायत क्रमांक और निजी कोड दोनों जाँचें।', 'तक्रार क्रमांक आणि खाजगी कोड दोन्ही तपासा.'],
  invalid: ['Check the information entered and try again.', 'जानकारी जाँचकर फिर प्रयास करें।', 'माहिती तपासून पुन्हा प्रयत्न करा.'],
  failed: ['The demo service could not be reached. Check your connection and try again.', 'डेमो सेवा से संपर्क नहीं हुआ। कनेक्शन जाँचकर फिर प्रयास करें।', 'डेमो सेवेशी संपर्क झाला नाही. जोडणी तपासून पुन्हा प्रयत्न करा.'],
  server: ['The service could not complete this request. Please try again.', 'सेवा अनुरोध पूरा नहीं कर सकी। फिर प्रयास करें।', 'सेवा विनंती पूर्ण करू शकली नाही. पुन्हा प्रयत्न करा.'],
  conflict: ['The case state has changed. Check the current status before continuing.', 'शिकायत की स्थिति बदल गई है। आगे बढ़ने से पहले स्थिति जाँचें।', 'तक्रारीची स्थिती बदलली आहे. पुढे जाण्यापूर्वी स्थिती तपासा.'],
  department: ['Assigned department', 'संबंधित विभाग', 'संबंधित विभाग'],
  due: ['Target date', 'लक्ष्य तारीख', 'अपेक्षित तारीख'],
  history: ['Action history', 'कार्रवाई का इतिहास', 'कारवाईचा इतिहास'],
  historyEmpty: ['No actions are available yet.', 'अभी कोई कार्रवाई उपलब्ध नहीं है।', 'अद्याप कोणतीही कारवाई उपलब्ध नाही.'],
  fixed: ['Issue fixed', 'समस्या हल हुई', 'समस्या सुटली'],
  unresolved: ['Still unresolved', 'अभी हल नहीं हुई', 'अजून सुटली नाही'],
  outcome: ['Your verdict', 'आपका निर्णय', 'तुमचा निर्णय'],
  nextStep: ['Next step', 'अगला कदम', 'पुढील पाऊल'],
  feedback: ['Feedback recorded.', 'प्रतिक्रिया दर्ज हुई।', 'अभिप्राय नोंदवला.'],
  pending: ['Awaiting assignment', 'आवंटन बाकी है', 'नेमणूक बाकी आहे'],
  unavailable: ['Unavailable', 'उपलब्ध नहीं है', 'उपलब्ध नाही'],
  details: ['Original service record (English)', 'मूल सेवा रिकॉर्ड (अंग्रेज़ी)', 'मूळ सेवा नोंद (इंग्रजी)'],
  retry: ['Retry confirmation', 'पुष्टि फिर करें', 'पुन्हा पुष्टी करा'],
} as const;

export const langIndex = {en:0, hi:1, mr:2} as const;
export type CitizenPhrase = keyof typeof phrases;
export function citizenText(locale:Locale) { return (key:CitizenPhrase) => phrases[key][langIndex[locale]]; }
export function errorPhrase(error: unknown): CitizenPhrase {
  if (!(error instanceof ApiError)) return 'failed';
  if ([403,404].includes(error.status)) return 'denied';
  if (error.status === 409) return 'conflict';
  return error.status === 422 ? 'invalid' : 'server';
}
export const stages:Record<string,readonly [string,string,string]> = {
  DRAFT:['Draft','मसौदा','मसुदा'], ASSIGNED:['Assigned','विभाग को सौंपी गई','विभागाला सोपवली'],
  HUMAN_REVIEW:['Human review','अधिकारी द्वारा समीक्षा','अधिकाऱ्याकडून तपासणी'], REOPENED:['Reopened','दोबारा खोली गई','पुन्हा उघडली'],
  CLOSED:['Closed','बंद','बंद'], AWAITING_CITIZEN:['Awaiting your verdict','आपके निर्णय की प्रतीक्षा','तुमच्या निर्णयाची प्रतीक्षा'],
};
export const nextSteps:typeof stages = {
  DRAFT:['Return to your report and confirm the draft.','अपने फ़ॉर्म में मसौदे की पुष्टि करें।','अर्जावर परत जाऊन मसुद्याची पुष्टी करा.'],
  ASSIGNED:['The demo department has the case. Check back for a completion update.','शिकायत डेमो विभाग के पास है। कार्रवाई का अपडेट यहाँ देखें।','तक्रार डेमो विभागाकडे आहे. कारवाईची नोंद येथे पाहा.'],
  HUMAN_REVIEW:['An officer needs to review the case. Check here for updates.','अधिकारी को समीक्षा करनी है। अपडेट यहाँ देखें।','अधिकाऱ्यांनी तपासणी करणे आवश्यक आहे. पुढील नोंदी इथे पाहा.'],
  REOPENED:['Your dispute is in the follow-up queue.','आपकी आपत्ति आगे की कार्रवाई के लिए दर्ज है।','तुमची हरकत पुढील कारवाईसाठी नोंदली आहे.'],
  CLOSED:['The case is closed. Keep the reference and this decision history.','शिकायत बंद है। क्रमांक और निर्णय का इतिहास संभालकर रखें।','तक्रार बंद आहे. क्रमांक आणि निर्णयाचा इतिहास जपून ठेवा.'],
  AWAITING_CITIZEN:['An officer recorded completion. Check the actual problem and give your verdict.','अधिकारी ने काम पूरा बताया है। समस्या जाँचकर अपना निर्णय दें।','अधिकाऱ्यांनी काम पूर्ण झाल्याची नोंद केली आहे. समस्या तपासून तुमचा निर्णय द्या.'],
};
