import { defineConfig } from 'mobilewright';

export default defineConfig({
  platform: 'android',
  bundleId: 'org.fossify.math',
  deviceName: /Pixel/,
  timeout: 30_000,
  testDir: './mobile',
});
