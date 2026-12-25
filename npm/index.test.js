"use strict";

const assert = require("node:assert/strict");
const path = require("node:path");
const test = require("node:test");
const { args, pluginDir, withSuprsonic } = require("./index.js");
const { version } = require("./package.json");

test("args are the folder and the name", () => {
  assert.deepEqual(args, ["--plugin-dirs", pluginDir, "--extractor-args", `suprsonic:via=yt-dlp-node/${version}`]);
  assert.ok(path.isAbsolute(pluginDir));
});

test("a wrapper without create, such as yt-dlp-exec, works too", () => {
  const asked = [];
  const wrapper = Object.assign((...given) => asked.push(given), { exec: (...given) => asked.push(given) });
  const run = withSuprsonic(wrapper);
  run("link", { format: "b", extractorArgs: "suprsonic:mode=never" }, { cwd: "/" });
  run.exec("link");
  const [[link, flags, options], [, bare]] = asked;
  assert.deepEqual([link, flags.format, options], ["link", "b", { cwd: "/" }]);
  assert.deepEqual(flags.extractorArgs, [`suprsonic:via=yt-dlp-node/${version}`, `suprsonic:via=yt-dlp-node/${version};mode=never`]);
  assert.deepEqual(bare.pluginDirs, [pluginDir]);
});
