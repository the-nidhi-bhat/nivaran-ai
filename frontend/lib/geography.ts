import {request} from './api';

export type GeoKind = 'region' | 'district' | 'subdistrict' | 'locality';
export type GeoItem = {
  kind: GeoKind; geoId: number; code: string; name: string; localName?: string;
  parentGeoId?: number; areaType?: string;
};
export type GeographicSelection = Partial<Record<GeoKind, GeoItem>>;
export type Pagination = {page: number; pages: number; total: number; returned: number};
export type GeoPage<T> = {items: T[]; pagination: Pagination};
type Row = {geo_id: number; name_en: string; name_local?: string; official_code?: string; district_code?: string; subdistrict_code?: string; locality_code?: string;
  region_ref?: number; district_ref?: number; subdistrict_ref?: number | null; area_type?: string; region_type?: string};
type Hit = {entity_type: GeoKind; geo_id: number; code: string; name_en: string; name_local?: string};
type ChainItem = {geo_id: number; code: string; name_en: string};
const codes = {region: 'official_code', district: 'district_code', subdistrict: 'subdistrict_code', locality: 'locality_code'} as const;
const keys = {region: 'regions', district: 'districts', subdistrict: 'subdistricts', locality: 'localities'} as const;
export const geoKinds: GeoKind[] = ['region', 'district', 'subdistrict', 'locality'];
const encode = encodeURIComponent;

export function pageFor(kind: GeoKind, value: GeographicSelection): {route: string; key: string} | null {
  switch (kind) {
    case 'region': return {route: '/regions', key: keys.region};
    case 'district': return value.region ? {route: `/states/${encode(value.region.code)}/districts`, key: keys.district} : null;
    case 'subdistrict': return value.district ? {route: `/districts/${encode(value.district.code)}/subdistricts`, key: keys.subdistrict} : null;
    case 'locality': return value.subdistrict ? {route: `/subdistricts/${encode(value.subdistrict.code)}/localities`, key: keys.locality} :
      value.district ? {route: `/municipalities?district_code=${encode(value.district.code)}`, key: 'municipalities'} : null;
  }
}
export async function browseGeography(kind: GeoKind, scope: {route: string; key: string}, page: number, signal: AbortSignal): Promise<GeoPage<GeoItem>> {
  const result = await request<{pagination: Pagination} & Record<string, Row[]>>(
    `/geography${scope.route}${scope.route.includes('?') ? '&' : '?'}page=${page}&limit=20`, {signal});
  return {pagination: result.pagination, items: result[scope.key].flatMap(row => {
    const code = row[codes[kind]];
    return code && (scope.key !== 'municipalities' || row.subdistrict_ref == null) ? [{kind, geoId: row.geo_id, code, name: row.name_en, localName: row.name_local,
      areaType: kind === 'region' ? row.region_type : row.area_type,
      parentGeoId: row.subdistrict_ref ?? row.district_ref ?? row.region_ref}] : [];
  })};
}
export async function searchGeography(query: string, page: number, signal: AbortSignal) {
  const data = await request<{results: Hit[]; pagination: Pagination}>(`/geography/search?query=${encode(query)}&page=${page}&limit=8`, {signal});
  return {items: data.results, pagination: data.pagination};
}
export async function resolveGeography(hit: Hit, signal: AbortSignal): Promise<GeographicSelection> {
  const data = await request<{resolution: string; hierarchy: Partial<Record<GeoKind, ChainItem>> | null}>(
    `/geography/hierarchy/${hit.geo_id}?entity_type=${hit.entity_type}`, {signal});
  if (data.resolution !== 'resolved' || !data.hierarchy?.region || data.hierarchy[hit.entity_type]?.geo_id !== hit.geo_id ||
      data.hierarchy[hit.entity_type]?.code !== hit.code) throw new Error('Unresolved geographic hierarchy');
  const selection: GeographicSelection = {};
  let parentGeoId: number | undefined;
  for (const kind of geoKinds) {
    const part = data.hierarchy[kind];
    if (!part) continue;
    selection[kind] = {kind, geoId: part.geo_id, code: part.code, name: part.name_en,
      localName: kind === hit.entity_type ? hit.name_local : undefined, parentGeoId};
    parentGeoId = part.geo_id;
  }
  return selection;
}
export function locationFields(value: GeographicSelection) {
  return {
    ...(value.district ? {district_code: value.district.code} : {}),
    ...(value.subdistrict ? {subdistrict_code: value.subdistrict.code} : {}),
    ...(value.locality ? {locality_code: value.locality.code} : {}),
  };
}
export function incidentFields(value: GeographicSelection) {
  return locationFields(value);
}
