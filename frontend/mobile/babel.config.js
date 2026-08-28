module.exports = function (api) {
  // Cache by env so Jest (NODE_ENV=test) gets a config without the NativeWind
  // JSX transform, which needs Metro's resolver to find its jsx-runtime.
  api.cache.using(() => process.env.NODE_ENV);
  const isTest = process.env.NODE_ENV === "test";

  return {
    presets: [
      ["babel-preset-expo", isTest ? {} : { jsxImportSource: "nativewind" }],
      ...(isTest ? [] : ["nativewind/babel"]),
    ],
  };
};
