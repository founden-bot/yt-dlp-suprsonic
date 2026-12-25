"use strict";

// Suprsonic's yt-dlp plugin, for programs that start yt-dlp from Node. yt-dlp works as before; a video the site refuses
// this machine comes through Suprsonic's API, with the key in SUPRSONIC_API_KEY.

const path = require("node:path");
const { version } = require("./package.json");

/** The folder for yt-dlp's --plugin-dirs. */
const pluginDir = path.join(__dirname, "plugins");

/** Who runs yt-dlp, which the plugin passes on with its requests. */
const says = (name) => `suprsonic:via=${name}`;

const viaNode = `yt-dlp-node/${version}`;

/** The two options to start yt-dlp with, before your own. */
const args = ["--plugin-dirs", pluginDir, "--extractor-args", says(viaNode)];

const list = (given) => (given === undefined || given === null ? [] : [given].flat());

/** youtube-dl-exec, or yt-dlp-exec, with the plugin in every call. Its functions and answers stay the same. */
function withSuprsonic(youtubedl, name = viaNode) {
  // yt-dlp keeps the last --extractor-args of a name, so settings of your own for the plugin take the name along.
  const flagsWith = (flags = {}) => ({
    ...flags,
    pluginDirs: [pluginDir, ...list(flags.pluginDirs)],
    extractorArgs: [says(name), ...list(flags.extractorArgs).map((arg) => (/^suprsonic:/.test(arg) ? `${says(name)};${arg.slice(10)}` : arg))],
  });
  const run = (url, flags, options) => youtubedl(url, flagsWith(flags), options);
  Object.assign(run, youtubedl);
  run.exec = (url, flags, options) => youtubedl.exec(url, flagsWith(flags), options);
  if (youtubedl.create) run.create = (binary) => withSuprsonic(youtubedl.create(binary), name);
  if (youtubedl.youtubeDl) run.youtubeDl = run;
  return run;
}

module.exports.args = args;
module.exports.pluginDir = pluginDir;
module.exports.withSuprsonic = withSuprsonic;
