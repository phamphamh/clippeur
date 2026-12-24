import { Config } from "@remotion/cli/config";

Config.setEntryPoint("src/index.ts");
// 6 cœurs par rendu : baisse ce nombre sur un petit Mac.
Config.setConcurrency(6);
Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(92);
Config.setCodec("h264");
Config.setCrf(18);
Config.setPixelFormat("yuv420p");
if (process.env.MONTAGE_NAVIGATEUR) Config.setBrowserExecutable(process.env.MONTAGE_NAVIGATEUR);
