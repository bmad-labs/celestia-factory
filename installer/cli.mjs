#!/usr/bin/env node
import path from "node:path";
import { parseArgs } from "node:util";

import { EXIT_FAILED, EXIT_INVALID, askPresetOn, install, runToolCheckWithUv } from "./install.mjs";

const USAGE = "Usage: npx celestia-factory install [--stack node|python|go|other] [--main-branch <branch>] [--force]";

async function main(argv) {
  let parsed;
  try {
    parsed = parseArgs({
      args: argv,
      options: { stack: { type: "string" }, "main-branch": { type: "string" }, force: { type: "boolean" } },
      allowPositionals: true,
    });
  } catch (error) {
    console.log(`CF101: ${error.message}\n${USAGE}`);
    return EXIT_INVALID;
  }
  if (parsed.positionals.length !== 1 || parsed.positionals[0] !== "install") {
    const command = parsed.positionals.join(" ");
    console.log(`CF101: ${command ? `unknown command "${command}"` : "no command given"}.\n${USAGE}`);
    return EXIT_INVALID;
  }

  const packageRoot = path.resolve(import.meta.dirname, "..");
  return install({
    packageRoot,
    targetRoot: process.cwd(),
    runToolCheck: () => runToolCheckWithUv(packageRoot),
    askPreset: () => askPresetOn(process.stdin, process.stdout),
    stack: parsed.values.stack,
    mainBranch: parsed.values["main-branch"],
    force: parsed.values.force,
    print: (line) => console.log(line),
  });
}

try {
  process.exitCode = await main(process.argv.slice(2));
} catch (error) {
  console.error(error);
  console.log("CF999: unexpected error; the detail is above.");
  process.exitCode = EXIT_FAILED;
}
