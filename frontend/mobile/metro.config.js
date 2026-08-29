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

/*
 * `@google/genai` ships three builds behind an `exports` map — `browser`,
 * `node`, and a platform-agnostic `default` that only exists to throw
 * "This feature requires the web or Node specific @google/genai
 * implementation" the moment you open a Live session. Metro matches none of
 * the conditions, so it lands on that stub, and Metro's own subpath handling
 * would not resolve the documented `@google/genai/web` escape hatch either.
 *
 * Node resolves the subpath correctly, so we ask Node once here and pin both
 * specifiers to the answer. React Native has `WebSocket`, which is all the web
 * build needs.
 */
const genaiWeb = require.resolve("@google/genai/web");
const baseResolveRequest = config.resolver.resolveRequest;

config.resolver.resolveRequest = (context, moduleName, platform) => {
  if (moduleName === "@google/genai" || moduleName === "@google/genai/web") {
    return { type: "sourceFile", filePath: genaiWeb };
  }
  return (baseResolveRequest ?? context.resolveRequest)(context, moduleName, platform);
};

module.exports = withNativeWind(config, { input: "./global.css" });
