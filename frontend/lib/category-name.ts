import type {Category} from './api';
import type {Locale} from './i18n';

const names:Record<string,readonly [string,string]> = {
  'Potholes / damaged roads': ['गड्ढे या क्षतिग्रस्त सड़कें','खड्डे किंवा खराब रस्ते'],
  'Footpath / sidewalk damage': ['क्षतिग्रस्त फुटपाथ','पदपथाची दुरुस्ती'],
  'Pipeline leakage': ['पाइपलाइन में रिसाव','पाइपलाइन गळती'],
  'Irregular water supply': ['अनियमित जलापूर्ति','अनियमित पाणीपुरवठा'],
  'Water quality concern': ['पानी की गुणवत्ता','पाण्याची गुणवत्ता'],
  'Missed waste collection': ['कूड़ा नहीं उठाया गया','कचरा उचलला नाही'],
  'Open dumping / litter': ['खुले में कचरा','उघड्यावर कचरा'],
  'Blocked drainage': ['बंद नाली','तुंबलेली गटारे'],
  'Streetlight not working': ['सड़क की लाइट खराब','रस्त्यावरील दिवा बंद'],
  'Exposed wire / electrical hazard': ['खुला तार या बिजली का खतरा','उघडी तार किंवा विजेचा धोका'],
  'Public health centre facility issue': ['जन स्वास्थ्य केंद्र की सुविधाएँ','सार्वजनिक आरोग्य केंद्रातील सुविधा'],
  'Unsafe public sanitation condition': ['सार्वजनिक स्वच्छता का खतरा','सार्वजनिक स्वच्छतेचा धोका'],
  'Delayed certificate / record service': ['प्रमाणपत्र या दस्तावेज़ में देरी','प्रमाणपत्र किंवा नोंद मिळण्यास विलंब'],
  'Land record correction request': ['भूमि रिकॉर्ड में सुधार','जमिनीच्या नोंदीत दुरुस्ती'],
  'Gram panchayat service issue': ['ग्राम पंचायत सेवा','ग्रामपंचायत सेवा'],
  'Public park / public space maintenance': ['पार्क या सार्वजनिक जगह का रखरखाव','उद्यान किंवा सार्वजनिक जागेची देखभाल'],
  'Women safety / harassment concern': ['महिलाओं की सुरक्षा या उत्पीड़न','महिला सुरक्षा किंवा छळ'],
  'Child safety / protection concern': ['बाल सुरक्षा या संरक्षण','बालसुरक्षा किंवा संरक्षण'],
  'Welfare scheme application delay': ['कल्याण योजना के आवेदन में देरी','कल्याण योजनेच्या अर्जास विलंब'],
  'Government school infrastructure issue': ['सरकारी स्कूल की सुविधाएँ','शासकीय शाळेतील पायाभूत सुविधा'],
  'Bus stop / public transport facility issue': ['बस स्टॉप या सार्वजनिक परिवहन','बसथांबा किंवा सार्वजनिक वाहतूक'],
  'Agricultural extension service request': ['कृषि सलाह सेवा','कृषी विस्तार सेवेची विनंती'],
  'Irrigation support / canal maintenance': ['सिंचाई या नहर का रखरखाव','सिंचन किंवा कालव्याची देखभाल'],
  'Veterinary service access issue': ['पशु चिकित्सा सेवा','पशुवैद्यकीय सेवा'],
  'Ration shop service grievance': ['राशन दुकान की सेवा','रेशन दुकानाची सेवा'],
  'Threat / immediate public safety concern': ['तत्काल सार्वजनिक सुरक्षा खतरा','सार्वजनिक सुरक्षेला तातडीचा धोका'],
  'Localised flooding / storm damage': ['स्थानीय बाढ़ या तूफान की क्षति','स्थानिक पूर किंवा वादळी नुकसान'],
  'Complaint routed to wrong department': ['गलत विभाग को भेजी शिकायत','चुकीच्या विभागाकडे पाठवलेली तक्रार'],
  'Repeated unresolved civic issue': ['बार-बार अनसुलझी नागरिक समस्या','वारंवार न सुटलेली नागरी समस्या'],
  'Confidential medical-service access concern': ['गोपनीय चिकित्सा सेवा की उपलब्धता','गोपनीय वैद्यकीय सेवा मिळण्यात अडचण'],
};
export function categoryName(item:Pick<Category,'subcategory'>, locale:Locale) {
  if(locale === 'en') return item.subcategory;
  return names[item.subcategory]?.[locale === 'hi' ? 0 : 1] ?? item.subcategory;
}
