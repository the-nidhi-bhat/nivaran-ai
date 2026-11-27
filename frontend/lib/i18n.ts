import en from '@/messages/en.json';import hi from '@/messages/hi.json';import mr from '@/messages/mr.json';
export type Locale='en'|'hi'|'mr';
const messages={en,hi,mr};
export function copy(locale:Locale){return messages[locale];}
