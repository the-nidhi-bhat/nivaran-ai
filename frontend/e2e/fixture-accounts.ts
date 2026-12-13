import {randomBytes} from 'node:crypto';
import {expect, type APIRequestContext, type Page} from '@playwright/test';

export const api = process.env.E2E_API_URL || 'http://127.0.0.1:8124';
export async function register(request:APIRequestContext,district_code?:string){
  const username='citizen-qa-'+randomBytes(5).toString('hex');
  const password=randomBytes(24).toString('hex');
  const res=await request.post(api+'/api/auth/register',{data:{username,password,email:username+'@example.test',district_code}});
  expect(res.status()).toBe(201);
  const row=await res.json();
  return {username,password,id:row.user.user_id,token:row.access_token};
}

export async function signIn(page:Page, account:{username:string;password:string}){
  await page.goto('/login');
  await page.getByLabel('Username or email').fill(account.username);
  await page.getByLabel('Password',{exact:true}).fill(account.password);
  await page.getByRole('button',{name:'Sign in',exact:true}).click();
  await expect(page).toHaveURL('/citizen/dashboard');
  await expect(page.getByRole('heading',{name:'Citizen dashboard'})).toBeVisible();
}
