import {test} from '@playwright/test';

import {verifyRepair} from './verified-repair';
test.skip(!process.env.PHASE1_FIXTURE,'Run with the isolated synthetic FastAPI fixture.');
test.use({trace:'off',video:'off',screenshot:'off',actionTimeout:12000,
  launchOptions:{args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']}});

test('citizen dispute, regional clearance, corrective work and verified closure', async ({page,request,browser}) => {
  await verifyRepair({page,request,browser}, true);
});
