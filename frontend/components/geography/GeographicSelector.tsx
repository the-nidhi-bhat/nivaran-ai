'use client';

import {useCallback, useId, useState} from 'react';
import {Alert, Button, EmptyState, Field, Skeleton} from '@/components/design-system/Primitives';
import {useAccountCopy} from '@/components/account/copy';
import {useResource} from '@/components/account/use-resource';
import {browseGeography, geoKinds, pageFor, resolveGeography, searchGeography, type GeoItem, type GeoKind, type GeographicSelection, type Pagination} from '@/lib/geography';
import {ApiError, request} from '@/lib/api';

const readScope = (signal:AbortSignal) => request<{geography?:{scope?:string}}>('/health',{signal});
const label = {region: 'State or union territory', district: 'District', subdistrict: 'Subdistrict', locality: 'Locality'};
const display = (item: GeoItem, locale: string) => locale !== 'en' && item.localName ? item.localName : item.name;

function Pages({data, onPage}: {data: Pagination; onPage: (page: number) => void}) {
  const {t, locale} = useAccountCopy();
  if (data.pages < 2) return null;
  const number = new Intl.NumberFormat(locale);
  return <div className="geo-pages">
    <Button disabled={data.page <= 1} onClick={() => onPage(data.page - 1)}>{t('Previous')}</Button>
    <span role="status">{t('Page')} {number.format(data.page)} / {number.format(data.pages)}</span>
    <Button disabled={data.page >= data.pages} onClick={() => onPage(data.page + 1)}>{t('Next')}</Button>
  </div>;
}

function GeographicState({error, retry}: {error?: unknown; retry: () => void}) {
  const {t} = useAccountCopy();
  return error ? <Alert error>{t(error instanceof ApiError && error.status === 503
    ? 'Geographic reference data is unavailable.' : 'The service could not complete the request. Try again.')} <Button onClick={retry}>{t('Retry')}</Button></Alert>
    : <Skeleton label={t('Loading locations…')}/>;
}

function Level({kind, scope, selected, onSelect, disabled}: {
  kind: GeoKind; scope: NonNullable<ReturnType<typeof pageFor>>; selected?: GeoItem;
  onSelect: (item?: GeoItem) => void; disabled: boolean;
}) {
  const {t, locale} = useAccountCopy();
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const {route, key} = scope;
  const load = useCallback((signal: AbortSignal) => browseGeography(kind, {route, key}, page, signal), [kind, route, key, page, retry]);
  const result = useResource(load);
  const choices = result?.data?.items ?? [];
  const items = selected && !choices.some(item => item.geoId === selected.geoId) ? [selected, ...choices] : choices;
  return <div className="geo-level">
    <Field label={t(label[kind])}><select value={selected?.geoId ?? ''} disabled={disabled || (!result?.data && !selected)}
      onChange={event => onSelect(items.find(item => String(item.geoId) === event.target.value))}>
      <option value="">{t('Select a location')}</option>
      {items.map(item => <option key={item.geoId} value={item.geoId}>
        {display(item, locale)} · {item.code}{item.areaType ? ` · ${item.areaType}` : ''}
      </option>)}
    </select></Field>
    {!result?.data ? <GeographicState error={result?.error} retry={() => setRetry(value => value + 1)}/> :
      <>{!choices.length && <EmptyState>{t('No locations found.')}</EmptyState>}<Pages data={result.data.pagination} onPage={setPage}/></>}
  </div>;
}

function GeographicSearch({onChange, disabled}: {onChange: (selection: GeographicSelection) => void; disabled: boolean}) {
  const {t} = useAccountCopy();
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const term = query.trim();
  const load = useCallback((signal: AbortSignal) => searchGeography(term, page, signal), [term, page, retry]);
  const result = useResource(term && !disabled ? load : null, 300, 120000);
  return <div className="geo-search">
    <Field label={t('Search by name or code')}><input type="search" value={query} maxLength={120} disabled={disabled}
      onChange={event => {setQuery(event.target.value); setPage(1);}}/></Field>
    <small>{t('Search can select a new state or district.')}</small>
    {term && !disabled && (!result?.data ? <GeographicState error={result?.error} retry={() => setRetry(value => value + 1)}/> :
      !result.data.items.length ? <EmptyState>{t('No locations found.')}</EmptyState> : <>
        <ul className="geo-results">{result.data.items.map(hit =>
          <SearchHit key={hit.entity_type+'-'+hit.geo_id} hit={hit} onChoose={chain=>{onChange(chain);setQuery('');}}/>
        )}</ul>
        <Pages data={result.data.pagination} onPage={setPage}/>
      </>)}
  </div>;
}

// Resolve each hierarchy independently. A slow locality must not hide a verified district.
function SearchHit({hit, onChoose}: {
  hit: Parameters<typeof resolveGeography>[0];
  onChoose: (chain: GeographicSelection) => void;
}) {
  const {t,locale} = useAccountCopy();
  const [attempt,retry] = useState(0);
  const resolve = useCallback((signal: AbortSignal) => resolveGeography(hit, signal), [hit, attempt]);
  const result = useResource(resolve, 0, 120000);
  const chain = result?.data;
  if (!chain) {
    const error = result?.error;
    const unresolved = error instanceof Error && (error.message === 'Unresolved geographic hierarchy' ||
      (error instanceof ApiError && error.status === 404));
    return <li>{hit.name_en} · {hit.code} · {unresolved ? t('The location has no verified hierarchy.') :
      <GeographicState error={error} retry={()=>retry(n=>n+1)}/>}</li>;
  }
  return <li><Button onClick={() => onChoose(chain)}>
    {geoKinds.flatMap(kind => chain[kind] ? [display(chain[kind]!, locale)] : []).join(' / ')} · {hit.code}
  </Button></li>;
}

function ReferenceList({title, route, responseKey, fields}: {title: string; route: string; responseKey: string; fields: string[]}) {
  const {t} = useAccountCopy();
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const load = useCallback((signal: AbortSignal) => request<{pagination: Pagination} & Record<string, Array<Record<string, string | number | null>>>>(
    `/geography${route}${route.includes('?') ? '&' : '?'}page=${page}&limit=10`, {signal}), [route, page, retry]);
  const result = useResource(load);
  const data = result?.data;
  return <section><h3>{t(title)}</h3>{!data ? <GeographicState error={result?.error} retry={() => setRetry(value => value + 1)}/> :
    !data[responseKey].length ? <EmptyState>{t('No locations found.')}</EmptyState> : <>
      <ul className="geo-results">{data[responseKey].map((item, index) => <li key={index}>
        {fields.flatMap(key => item[key] != null ? [item[key]] : []).join(' · ')}
      </li>)}</ul>
      <Pages data={data.pagination} onPage={setPage}/>
    </>}</section>;
}

function References({value}: {value: GeographicSelection}) {
  const {t} = useAccountCopy();
  const [open, setOpen] = useState(false);
  const [pin, setPin] = useState('');
  const [lookup, setLookup] = useState('');
  const [village, setVillage] = useState('');
  const [villageLookup, setVillageLookup] = useState('');
  return <details onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{t('Location details')}</summary>
    {open && <div>
      <p>{t('These references are informational. The form submits only the selected administrative codes.')}</p>
      {value.locality && <ReferenceList key={value.locality.geoId} title="Ward references" route={`/ulb-wards?locality_geo_id=${value.locality.geoId}`}
        responseKey="ulb_wards" fields={['name_en', 'ward_name', 'ward_code']}/>}
      {value.district && <ReferenceList key={value.district.geoId} title="Panchayat references" route={`/pri-bodies?district_code=${encodeURIComponent(value.district.code)}`}
        responseKey="pri_bodies" fields={['name_en', 'pri_name', 'pri_type', 'pri_code']}/>}
      <Field label={t('PIN code')}><input inputMode="numeric" value={pin} onChange={event => {setPin(event.target.value); setLookup('');}} maxLength={6}/></Field>
      <Button disabled={!/^\d{6}$/.test(pin)} onClick={() => setLookup(pin)}>{t('PIN lookup')}</Button>
      {lookup && <ReferenceList key={lookup} title="PIN lookup" route={`/pin-mappings?pincode=${lookup}`}
        responseKey="pincode_mappings" fields={['pincode', 'entity_type', 'entity_code']}/>}
      <Field label={t('Village code')}><input value={village} maxLength={32} onChange={event => {setVillage(event.target.value); setVillageLookup('');}}/></Field>
      <Button disabled={!village.trim()} onClick={() => setVillageLookup(village.trim())}>{t('Village mapping lookup')}</Button>
      {villageLookup && <ReferenceList key={villageLookup} title="Village mapping lookup" route={`/village-mappings?village_code=${encodeURIComponent(villageLookup)}`}
        responseKey="village_mappings" fields={['village_code', 'pri_code']}/>}
    </div>}
  </details>;
}

export default function GeographicSelector({value, onChange, legend, disabled = false, showReferences = true}: {
  value: GeographicSelection; onChange: (value: GeographicSelection) => void; legend: string;
  disabled?: boolean; showReferences?: boolean;
}) {
  const {t, locale} = useAccountCopy();
  const country = useId();
  const scope = useResource(readScope)?.data?.geography?.scope;
  const scopeNote = scope==='operator_supplied'
    ? {en:'Select a location across India. This demo has no confirmed officer assignment outside its sample Nanded jurisdiction.',hi:'भारत में कोई भी स्थान चुनें। नांदेड़ के नमूना क्षेत्र के बाहर अधिकारी की नियुक्ति की पुष्टि नहीं है।',mr:'भारतातील ठिकाण निवडा. नांदेडच्या नमुना क्षेत्राबाहेर अधिकारी नेमणुकीची पुष्टी नाही.'}
    : scope==='synthetic_nanded_district_demonstration'
    ? {en:'This demo uses sample locations in Nanded district.',hi:'इस डेमो में नांदेड़ जिले के नमूना स्थान हैं।',mr:'या प्रात्यक्षिकात नांदेड जिल्ह्यातील नमुना ठिकाणे आहेत.'}
    : null;
  const [browseOpen, setBrowseOpen] = useState(false);
  function select(kind: GeoKind, item?: GeoItem) {
    const index = geoKinds.indexOf(kind);
    const next = Object.fromEntries(geoKinds.slice(0, index).filter(parent => value[parent]).map(parent => [parent, value[parent]]));
    onChange(item ? {...next, [kind]: item} : next);
  }
  const summary = geoKinds.flatMap(kind => value[kind] ? [display(value[kind]!, locale)] : []);
  return <fieldset className="geo-selector" disabled={disabled}>
    <legend>{legend}</legend>
    <div className="geo-country" id={country}>{t('Country')} · {t('India')}</div>
    {scopeNote && <small>{scopeNote[locale]}</small>}
    {summary.length > 0 && <div className="geo-selected">
      <span role="status">{t('Location selected')} · {summary.join(' / ')}</span>
      <Button onClick={() => onChange({})}>{t('Clear location')}</Button>
    </div>}
    <details open={browseOpen} onToggle={event => setBrowseOpen(event.currentTarget.open)}>
      <summary>{t('Select a location')}</summary>
      {browseOpen && <div className="geo-levels">{geoKinds.map(kind => {
        const scope = pageFor(kind, value);
        return scope ? <Level key={kind + scope.route} kind={kind} scope={scope} selected={value[kind]} disabled={disabled}
          onSelect={item => select(kind, item)}/> : null;
      })}</div>}
    </details>
    <details><summary>{t('Find a location across India')}</summary>
      <GeographicSearch onChange={selection => {onChange(selection); setBrowseOpen(true);}} disabled={disabled}/>
    </details>
    {showReferences && <References value={value}/>}
  </fieldset>;
}
