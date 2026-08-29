const { getDefaultConfig } = require("expo/metro-config");
const { withNativeWind } = require("nativewind/metro");
const path = require("path");

const config = getDefaultConfig(__dirname);
// Keep Expo's own watchFolders (it adds the workspace root for monorepos) and
// add the shared package's source on top — replacing the array drops them.
config.watchFolders = [...(config.watchFolders ?? []), path.resolve(__dirname, "../shared")];
config.resolver.nodeModulesPaths = [
  path.resolve(__dirname, "node_modules"),
  path.resolve(__dirname, "../node_modules"),
];

module.exports = withNativeWind(config, { input: "./global.css" });
