import type {Locale} from '@/lib/i18n';

// Keep interface text separate from citizen records and backend decision codes.
type Text = readonly [string, string, string];
const languages = {en: 0, hi: 1, mr: 2} as const;
export function localized(locale: Locale, text: Text) { return text[languages[locale]]; }

export const words = {
  thesis: ['CLOSED ≠ RESOLVED', 'बंद ≠ समाधान', 'बंद ≠ निराकरण'],
  title: ['From complaint to', 'शिकायत से', 'तक्रारीपासून'],
  emphasis: ['verified resolution.', 'समाधान की पुष्टि तक।', 'उपायाच्या खात्रीपर्यंत.'],
  intro: ['Report issues in your language. Understand what happens next. Follow the action taken. Confirm whether the problem was actually resolved.', 'अपनी भाषा में शिकायत करें। अगला कदम समझें, कार्रवाई देखें और बताएं कि समस्या सचमुच हल हुई या नहीं।', 'तुमच्या भाषेत तक्रार करा. पुढची पायरी समजून घ्या, कारवाई पाहा आणि समस्या खरोखर सुटली का ते सांगा.'],
  report: ['Report a grievance','शिकायत दर्ज करें','तक्रार नोंदवा'],
  track: ['Track my grievance','मेरी शिकायत देखें','माझी तक्रार पाहा'],
  explore: ['Explore how NIVARAN works','निवारण कैसे काम करता है','निवारण कसे काम करते'],
  map: ['Case pathway','शिकायत का मार्ग','तक्रारीचा मार्ग'],
  example: ['Illustrative workflow','उदाहरण प्रक्रिया','प्रक्रियेचे उदाहरण'],
  trust: ['Local AI assists analysis. Deterministic rules authorize actions. Citizens verify outcomes.','स्थानीय एआई विश्लेषण में मदद करता है। निर्धारित नियम कार्रवाई अधिकृत करते हैं। नागरिक परिणाम की पुष्टि करते हैं।','स्थानिक एआय विश्लेषणात मदत करते. निश्चित नियम कारवाई अधिकृत करतात. नागरिक परिणामाची खात्री करतात.'],
  demo: ['Demonstration platform using synthetic grievance data. Not connected to a live government grievance service.','यह डेमो काल्पनिक शिकायतों का उपयोग करता है। यह किसी सरकारी शिकायत सेवा से जुड़ा नहीं है।','हे प्रात्यक्षिक काल्पनिक तक्रारींवर आधारित आहे. याचा सरकारी तक्रार सेवेशी संबंध नाही.'],
  services: ['Citizen services','नागरिक सेवाएं','नागरिक सेवा'],
  easy: ['Easy Mode','आसान मोड','सोपे पर्याय'],
  how: ['How your case moves','आपकी शिकायत कैसे आगे बढ़ती है','तुमची तक्रार कशी पुढे जाते'],
  scenario: ['Explore a grievance journey','शिकायत की प्रक्रिया समझें','तक्रारीचा प्रवास पाहा'],
  simulation: ['Choose a synthetic example. These examples do not create or update a complaint.','एक काल्पनिक उदाहरण चुनें। इससे कोई शिकायत दर्ज या बदली नहीं जाती।','एक काल्पनिक उदाहरण निवडा. यामुळे तक्रार नोंदवली किंवा बदलली जात नाही.'],
  capabilities: ['Inside NIVARAN','निवारण की क्षमताएं','निवारणची कार्यपद्धती'],
  preview: ['Example screen','स्क्रीन का उदाहरण','पडद्यावरील उदाहरण'],
  inclusion: ['File with support','सहायता के साथ शिकायत करें','मदतीने तक्रार नोंदवा'],
  inclusionText: ['Choose English, हिन्दी or मराठी in the header. Easy Mode keeps the main services in view. A trusted helper can assist with your consent. If voice recording is unavailable, type your complaint.','ऊपर English, हिन्दी या मराठी चुनें। आसान मोड मुख्य सेवाएं दिखाता है। आपकी सहमति से भरोसेमंद व्यक्ति मदद कर सकता है। आवाज़ रिकॉर्ड न हो तो शिकायत लिखें।','वर English, हिन्दी किंवा मराठी निवडा. सोप्या पर्यायांत मुख्य सेवा दिसतात. तुमच्या संमतीने विश्वासू व्यक्ती मदत करू शकते. आवाज नोंदवता आला नाही तर तक्रार लिहा.'],
  privacy: ['Your say in every case','हर शिकायत में आपका अधिकार','प्रत्येक तक्रारीत तुमचा सहभाग'],
  privacyText: ['Review before confirming. Each complaint keeps its own reference. Sensitive cases require human handling. Officers record authorized actions. You can dispute a repair. The audit trail records decisions and reasons.','पुष्टि से पहले विवरण जांचें। हर शिकायत का अलग नंबर रहता है। संवेदनशील मामलों में अधिकारी समीक्षा करते हैं। अधिकारी अधिकृत कार्रवाई दर्ज करते हैं। आप समाधान पर आपत्ति कर सकते हैं। निर्णय और कारण दर्ज होते हैं।','पुष्टीपूर्वी तपशील तपासा. प्रत्येक तक्रारीचा स्वतंत्र क्रमांक राहतो. संवेदनशील प्रकरणे मानवी तपासणीसाठी जातात. अधिकारी अधिकृत कारवाई नोंदवतात. उपाय मान्य नसल्यास हरकत नोंदवा. निर्णय व कारणांची नोंद राहते.'],
  closing: ['Every grievance deserves an accountable outcome.','हर शिकायत का जवाब मिलना चाहिए।','प्रत्येक तक्रारीच्या निकालाची जबाबदारी असावी.'],
  offline: ['You are offline. Eligible text drafts can be saved on this device for later review.','इंटरनेट उपलब्ध नहीं है। अनुमत लिखित मसौदे बाद के लिए इस डिवाइस पर सहेज सकते हैं।','इंटरनेट उपलब्ध नाही. परवानगी असलेले लिखित मसुदे नंतर तपासण्यासाठी या उपकरणावर जतन करता येतात.'],
} satisfies Record<string, Text>;

export const nodes = [
  [['Citizen','नागरिक','नागरिक'],['Describe the issue in your own words.','समस्या अपने शब्दों में बताएं।','तुमच्या शब्दांत समस्या सांगा.']],
  [['Understanding','समझ','आकलन'],['The system extracts bounded advisory fields and asks for missing information.','सिस्टम सीमित सलाहकारी विवरण निकालता है और कमी हुई जानकारी पूछता है।','प्रणाली मर्यादित सल्लागार तपशील काढते आणि आवश्यक माहिती विचारते.']],
  [['Policy gate','नियम जांच','नियम तपासणी'],['Category rules determine which actions are permitted.','श्रेणी के नियम बताते हैं कि कौन सी कार्रवाई अनुमत है।','वर्गवारीचे नियम कोणती कारवाई करता येईल ते ठरवतात.']],
  [['Officer action','अधिकारी की कार्रवाई','अधिकाऱ्याची कारवाई'],['An authorized officer records work on the case.','अधिकृत अधिकारी कार्रवाई दर्ज करता है।','अधिकृत अधिकारी केलेल्या कामाची नोंद करतो.']],
  [['Evidence','कार्रवाई का रिकॉर्ड','कामाची नोंद'],['The officer records a completion claim for review.','अधिकारी समीक्षा के लिए काम पूरा होने का दावा दर्ज करता है।','तपासणीसाठी अधिकारी काम पूर्ण झाल्याची नोंद करतो.']],
  [['Citizen verdict','नागरिक का निर्णय','नागरिकाचा निर्णय'],['Confirm a repair or report that the issue remains.','मरम्मत की पुष्टि करें या बताएं कि समस्या बाकी है।','दुरुस्तीची खात्री द्या किंवा समस्या कायम असल्याचे सांगा.']],
] satisfies [Text, Text][];

export const services = [
  [words.report,['Describe the issue and review your details before confirming.','समस्या बताएं और पुष्टि से पहले विवरण जांचें।','समस्या सांगा आणि पुष्टी करण्यापूर्वी तपशील तपासा.']],
  [words.track,['Use your reference and private token to see updates.','स्थिति देखने के लिए नंबर और निजी कोड का उपयोग करें।','स्थिती पाहण्यासाठी क्रमांक व खाजगी कोड वापरा.']],
  [['Get assisted help','मदद लें','मदत घ्या'],['Let a trusted person guide you through the form.','भरोसेमंद व्यक्ति की मदद से फ़ॉर्म समझें।','विश्वासू व्यक्तीच्या मदतीने अर्ज समजून घ्या.']],
] satisfies [Text, Text][];

export const steps = [
  [['Report','शिकायत करें','तक्रार करा'],['Describe what happened and where.','क्या हुआ और कहां हुआ बताएं।','काय आणि कुठे घडले ते सांगा.']],
  [['Understand','समझें','समजून घ्या'],['Review editable suggestions or complete the form yourself.','सुझाव जांचें या स्वयं फ़ॉर्म भरें।','सूचना तपासा किंवा स्वतः अर्ज भरा.']],
  [['Confirm','पुष्टि करें','पुष्टी करा'],['Check the draft and explicitly submit it.','मसौदा जांचकर स्वयं भेजें।','मसुदा तपासून स्वतः सादर करा.']],
  [['Authorize','अनुमति तय करें','अनुमती ठरवा'],['Category rules route eligible cases or require human review.','श्रेणी के नियम मामले को विभाग या मानवीय समीक्षा के लिए भेजते हैं।','वर्गाच्या नियमांनुसार प्रकरण विभागाकडे किंवा मानवी तपासणीसाठी जाते.']],
  [['Act','कार्रवाई देखें','कारवाई पाहा'],['Read recorded actions in your timeline.','समयक्रम में दर्ज कार्रवाई देखें।','घटनाक्रमात नोंदवलेली कारवाई पाहा.']],
  [['Verify','पुष्टि करें','खात्री करा'],['Confirm the fix or say what remains unresolved.','समाधान की पुष्टि करें या शेष समस्या बताएं।','दुरुस्तीची खात्री करा किंवा उरलेली समस्या सांगा.']],
] satisfies [Text, Text][];

export const scenarios = [
  {name:['Routine case','सामान्य मामला','सामान्य प्रकरण'],title:['A village water pipe is leaking','गांव में पानी की पाइप लीक है','गावातील पाण्याची नळी गळते आहे'],path:[['Confirmed draft','पुष्ट मसौदा','पुष्टी झालेला मसुदा'],['Mock work order','डेमो कार्य आदेश','नमुना कार्यादेश'],['Citizen verification','नागरिक की पुष्टि','नागरिकाची खात्री']],reason:['An eligible routine category permits a mock work order after confirmation. An officer records completion before the citizen can confirm a fix.','पुष्टि के बाद पात्र सामान्य श्रेणी में डेमो कार्य आदेश बन सकता है। नागरिक की पुष्टि से पहले अधिकारी काम पूरा होने की नोंद करता है।','पुष्टीनंतर पात्र सामान्य वर्गवारीत नमुना कार्यादेश तयार होऊ शकतो. नागरिकाच्या खात्रीपूर्वी अधिकारी काम पूर्ण झाल्याची नोंद करतो.']},
  {name:['Sensitive case','संवेदनशील मामला','संवेदनशील प्रकरण'],title:['A resident needs a protected review','निवासी को संरक्षित समीक्षा चाहिए','रहिवाशाला संरक्षित तपासणी हवी आहे'],path:[['Confirmed draft','पुष्ट मसौदा','पुष्टी झालेला मसुदा'],['Protection rule','सुरक्षा नियम','संरक्षण नियम'],['Human review','मानवीय समीक्षा','मानवी तपासणी']],reason:['Sensitive or identity-protected categories require human handling. Automatic closure is blocked even when a completion claim exists.','संवेदनशील या पहचान-संरक्षित श्रेणियों में व्यक्ति द्वारा समीक्षा ज़रूरी है। काम पूरा होने का दावा होने पर भी स्वतः समापन रुकता है।','संवेदनशील किंवा ओळख संरक्षित वर्गवारीत मानवी तपासणी आवश्यक आहे. काम पूर्ण झाल्याची नोंद असली तरी स्वयंचलित समापन रोखले जाते.']},
  {name:['Deadline risk','समय सीमा का जोखिम','मुदतीचा धोका'],title:['A deadline approaches before a repair','मरम्मत से पहले समय सीमा पास आ रही है','दुरुस्तीपूर्वी मुदत जवळ आली आहे'],path:[['Open case','खुला मामला','चालू प्रकरण'],['Due-date check','समय सीमा जांच','मुदत तपासणी'],['Officer warning','अधिकारी को चेतावनी','अधिकाऱ्याला सूचना']],reason:['SLA Rescue compares the due date with the selected clock. A warning helps an officer prioritize work. It does not send a government escalation.','SLA Rescue तय तारीख को चुने गए समय से मिलाता है। चेतावनी से अधिकारी काम की प्राथमिकता तय कर सकता है। कोई सरकारी सूचना नहीं जाती।','SLA Rescue निवडलेल्या वेळेशी अंतिम मुदतीची तुलना करते. सूचनेवरून अधिकारी कामाचा प्राधान्यक्रम ठरवू शकतो. सरकारी विभागाला सूचना जात नाही.']},
] satisfies {name:Text;title:Text;path:Text[];reason:Text}[];

export const capabilities = [
  [['Multilingual intake','बहुभाषी शिकायत','बहुभाषिक तक्रार'], ['Type in English, Hindi or Marathi and receive editable advisory recommendations.','English, हिन्दी या मराठी में लिखें और संपादन योग्य सलाहकारी सुझाव प्राप्त करें।','English, हिन्दी किंवा मराठीमध्ये लिहा आणि संपादित करता येणारे सल्लागार शिफारसी मिळवा.'],['Complaint form · Editable draft','शिकायत फ़ॉर्म · संपादनीय मसौदा','तक्रार अर्ज · संपादता येणारा मसुदा']],
  [['Policy gate','नियम जांच','नियम तपासणी'],nodes[2][1],scenarios[1].path[2]],
  [['Case Memory','केस मेमोरी','केस मेमरी'],['Officers can retrieve protected-aware hybrid E5/BM25 evidence for permitted cases.','अधिकारी अनुमत मामलों के लिए संरक्षण-जागरूक हाइब्रिड E5/BM25 साक्ष्य प्राप्त कर सकते हैं।','अधिकारी मंजूर प्रकरणांसाठी संरक्षण-जागरूक हायब्रिड E5/BM25 पुरावे मिळवू शकतात.'],['Hybrid retrieval · Advisory','हाइब्रिड खोज · सलाह','हायब्रिड शोध · सल्ला']],
  [['RootCause Radar','रूटकॉज़ रडार','रूटकॉज रडार'],['Category and locality suggest related complaints. Each keeps its own reference.','श्रेणी व इलाके से संबंधित शिकायतों के सुझाव मिलते हैं। हर नंबर अलग रहता है।','वर्गवारी व परिसरानुसार संबंधित तक्रारी सुचवल्या जातात. प्रत्येकाचा क्रमांक स्वतंत्र राहतो.'],['Candidate group · Separate cases','संभावित समूह · अलग मामले','संभाव्य गट · स्वतंत्र प्रकरणे']],
  [['SLA Rescue','एसएलए रेस्क्यू','एसएलए रेस्क्यू'],scenarios[2].reason,scenarios[2].path[1]],
  [['ProofLock','प्रूफ़लॉक','प्रूफलॉक'],nodes[5][1],scenarios[0].path[2]],
  [['Setu offline drafts','सेतु ऑफ़लाइन मसौदे','सेतू ऑफलाइन मसुदे'],['Save eligible text on this device and review online. A saved draft is still unsubmitted.','अनुमत पाठ इस डिवाइस पर सहेजें और ऑनलाइन जांचें। सहेजा गया मसौदा भेजा नहीं गया है।','पात्र मजकूर या उपकरणावर जतन करा व ऑनलाइन तपासा. जतन केलेला मसुदा अद्याप दाखल झालेला नसतो.'],['Local draft · Resume online','स्थानीय मसौदा · ऑनलाइन जारी रखें','स्थानिक मसुदा · ऑनलाइन पुढे जा']],
  [['Saathi assisted filing','साथी की सहायता','साथीची मदत'],['A consenting helper can draft with the citizen and must stop before final confirmation.','अनुमति प्राप्त सहायक नागरिक के साथ मसौदा बना सकता है और अंतिम पुष्टि से पहले रोकता है।','संमती असलेला मदतनीस नागरिकासोबत मसुदा बनवू शकतो आणि अंतिम पुष्टीनंतर थांबतो.'],['Citizen consent · Helper boundary','नागरिक की सहमति · सहायक सीमा','नागरिकाची संमती · मदतनीस सीमा']],
  [['Trust Trail','ट्रस्ट ट्रेल','ट्रस्ट ट्रेल'],['Authorized views show recorded events, actors and policy reasons.','अधिकृत दृश्य में घटनाएं, कार्रवाई करने वाले और नियम के कारण दिखाई देते हैं।','अधिकृत दृश्यात घटना, कृती करणारे व नियमांची कारणे दिसतात.'],['Audit timeline · Recorded action','ऑडिट क्रम · दर्ज कार्रवाई','लेखापरीक्षण क्रम · नोंदलेली कारवाई']],
] satisfies [Text, Text, Text][];

export const portals = [
  ['citizen', ['Citizen','नागरिक','नागरिक'], ['File, track or verify a grievance','शिकायत दर्ज करें और परिणाम जांचें','तक्रार नोंदवा आणि निकाल तपासा']],
  ['officer', ['Officer','अधिकारी','अधिकारी'], ['Claim work and record evidence','काम लें और प्रमाण दर्ज करें','काम स्वीकारा आणि पुरावे नोंदवा']],
  ['admin', ['Regional administrator','क्षेत्रीय प्रशासक','प्रादेशिक प्रशासक'], ['Review deadlines, incidents and staff','समय सीमा, घटनाएं और कर्मचारी देखें','मुदती, घटना आणि कर्मचारी तपासा']],
  ['auditor', ['Auditor','लेखा परीक्षक','लेखापरीक्षक'], ['Inspect decisions and evidence in read-only mode','निर्णय और प्रमाण केवल पढ़ें','निर्णय आणि पुरावे फक्त वाचा']],
] as const;
