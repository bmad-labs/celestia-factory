import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { PassThrough } from "node:stream";
import { afterEach, beforeEach, test } from "node:test";

import {
  GUARD_COMMAND,
  GUARD_ENTRY,
  ITERM_ADVICE,
  STACK_PRESETS,
  TREES,
  askPresetOn,
  codeOwnersNote,
  findExecutable,
  install,
  mainBranchProblem,
  readTomlString,
  mergeGuardHook,
  repoSlug,
  resolveSshAlias,
  runToolCheckWithUv,
  sshHostName,
  writeCliShim,
} from "./install.mjs";

const PACKAGE_ROOT = path.resolve(import.meta.dirname, "..");
const CLI = path.join(PACKAGE_ROOT, "installer", "cli.mjs");
const ROLES = ["po", "architect", "operations-director", "review-lead", "delivery-manager", "dev", "validator"];
const TOOLS_PASS = async () => ({ exitCode: 0, output: "All 5 tools pass." });

let targetRoot;
let homeRoot;
let printed;

beforeEach(() => {
  targetRoot = fs.mkdtempSync(path.join(os.tmpdir(), "celestia-install-"));
  homeRoot = fs.mkdtempSync(path.join(os.tmpdir(), "celestia-home-"));
  printed = [];
});

afterEach(() => {
  fs.rmSync(targetRoot, { recursive: true, force: true });
  fs.rmSync(homeRoot, { recursive: true, force: true });
});

function options(overrides = {}) {
  return {
    packageRoot: PACKAGE_ROOT,
    targetRoot,
    runToolCheck: TOOLS_PASS,
    askPreset: async () => "other",
    stack: undefined,
    print: (line) => printed.push(line),
    homeRoot,
    gitRemote: () => null,
    findUv: () => null,
    ...overrides,
  };
}

function listFiles(directory) {
  return fs.readdirSync(directory, { recursive: true }).map((entry) => entry.toString());
}

function inTarget(...parts) {
  return path.join(targetRoot, ...parts);
}

function read(...parts) {
  return fs.readFileSync(path.join(...parts), "utf8");
}

function copyPackage() {
  const packageRoot = fs.mkdtempSync(path.join(os.tmpdir(), "celestia-package-"));
  for (const folder of ["installer", "runtime", "skills", "bmad-custom", "workflows"]) {
    fs.cpSync(path.join(PACKAGE_ROOT, folder), path.join(packageRoot, folder), { recursive: true });
  }
  return packageRoot;
}

const FACTORY_TOML = [".factory-runtime", "config", "factory.toml"];
const QUALITY_TOML = [".factory-runtime", "config", "quality.toml"];

test("should copy the 4 trees, write config and print the iTerm2 advice when installing into an empty dir", async () => {
  // Arrange
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 0);
  assert.equal(read(inTarget(".factory-runtime", "VERSION")), read(PACKAGE_ROOT, "runtime", "VERSION"));
  assert.ok(fs.existsSync(inTarget(".factory-runtime", "celestia", "apps", "cli_app.py")));
  for (const tree of [".claude/skills", "_bmad/custom", ".github/workflows", ".factory-runtime/sandbox"]) {
    assert.ok(fs.statSync(inTarget(tree)).isDirectory(), tree);
  }
  assert.equal(
    read(inTarget(".github", "workflows", "factory-quality.yml")),
    read(PACKAGE_ROOT, "workflows", "factory-quality.yml").replaceAll("__MAIN_BRANCH__", "main"),
  );
  assert.equal(
    read(inTarget("_bmad", "custom", "bmad-build-auto.toml")),
    read(PACKAGE_ROOT, "bmad-custom", "bmad-build-auto.toml"),
  );
  assert.equal(
    read(inTarget("_bmad", "custom", "bmad-retrospective.toml")),
    read(PACKAGE_ROOT, "bmad-custom", "bmad-retrospective.toml"),
  );
  const config = inTarget(".factory-runtime", "config");
  assert.ok(fs.existsSync(path.join(config, "factory.toml")));
  assert.ok(fs.existsSync(path.join(config, "quality.toml")));
  for (const role of ROLES) assert.ok(fs.existsSync(path.join(config, "profiles", `${role}.toml`)), role);
  for (const termSet of ["teyvat", "enterprise"]) {
    assert.ok(fs.existsSync(path.join(config, "term-sets", `${termSet}.toml`)), termSet);
  }
  const copied = listFiles(targetRoot);
  assert.deepEqual(
    copied.filter((file) => /(^|\/)(test_[^/]*\.py|conftest\.py|__pycache__|\.gitkeep)$/.test(file)),
    [],
  );
  assert.ok(printed.includes(ITERM_ADVICE));
});

test("should update Factory files, keep factory.toml and skip the iTerm2 advice when installing again", async () => {
  // Arrange
  await install(options());
  const factoryToml = inTarget(".factory-runtime", "config", "factory.toml");
  const factoryFile = inTarget(".factory-runtime", "celestia", "apps", "cli_app.py");
  const qualityToml = inTarget(".factory-runtime", "config", "quality.toml");
  fs.writeFileSync(factoryToml, "budget_usd_per_day = 80\n");
  fs.writeFileSync(qualityToml, "# mine\n");
  fs.writeFileSync(factoryFile, "# changed\n");
  printed = [];
  const askPreset = async () => assert.fail("the preset question must not be asked again");
  const target = install;

  // Act
  const exitCode = await target(options({ askPreset, stack: "python", force: true }));

  // Assert
  assert.equal(exitCode, 0);
  assert.equal(read(qualityToml), "# mine\n");
  assert.ok(printed.includes("quality.toml and factory.toml exist, so --stack python was not used."));
  assert.equal(read(factoryFile), read(PACKAGE_ROOT, "runtime", "celestia", "apps", "cli_app.py"));
  assert.equal(read(factoryToml), "budget_usd_per_day = 80\n");
  assert.ok(!printed.includes(ITERM_ADVICE));
});

test("should remove files the package dropped and keep User skills and config when installing again", async (t) => {
  // Arrange
  const packageRoot = copyPackage();
  t.after(() => fs.rmSync(packageRoot, { recursive: true, force: true }));
  fs.mkdirSync(path.join(packageRoot, "skills", "factory"), { recursive: true });
  fs.writeFileSync(path.join(packageRoot, "skills", "factory", "SKILL.md"), "factory skill\n");
  const droppedFromPackage = [
    path.join(packageRoot, "runtime", "celestia", "old.py"),
    path.join(packageRoot, "skills", "factory", "old.md"),
  ];
  for (const file of droppedFromPackage) fs.writeFileSync(file, "removed upstream\n");
  await install(options({ packageRoot }));
  for (const file of droppedFromPackage) fs.rmSync(file);
  const droppedModule = inTarget(".factory-runtime", "celestia", "old.py");
  const droppedSkillFile = inTarget(".claude", "skills", "factory", "old.md");
  const userSkill = inTarget(".claude", "skills", "my-skill", "SKILL.md");
  fs.mkdirSync(path.dirname(userSkill));
  fs.writeFileSync(userSkill, "mine\n");
  fs.writeFileSync(inTarget(...FACTORY_TOML), "budget_usd_per_day = 80\n");
  const target = install;

  // Act
  const exitCode = await target(options({ packageRoot }));

  // Assert
  assert.equal(exitCode, 0);
  assert.ok(!fs.existsSync(droppedModule));
  assert.ok(!fs.existsSync(droppedSkillFile));
  assert.equal(read(inTarget(".claude", "skills", "factory", "SKILL.md")), "factory skill\n");
  assert.equal(read(userSkill), "mine\n");
  assert.equal(read(inTarget(...FACTORY_TOML)), "budget_usd_per_day = 80\n");
});

const CLI_FILE = [".factory-runtime", "celestia", "apps", "cli_app.py"];
const DEV_SKILL = [".claude", "skills", "factory-dev", "SKILL.md"];
const MANIFEST = [".factory-runtime", "MANIFEST.json"];

test("should list each changed, added and deleted Factory file and copy nothing when the product changed them", async () => {
  // Arrange
  await install(options());
  const added = [".factory-runtime", "celestia", "local_fix.py"];
  const deleted = [".factory-runtime", "celestia", "apps", "hook_app.py"];
  const workflow = [".github", "workflows", "factory-quality.yml"];
  fs.writeFileSync(inTarget(...CLI_FILE), "# my fix\n");
  fs.writeFileSync(inTarget(...DEV_SKILL), "my skill\n");
  fs.writeFileSync(inTarget(...added), "# mine\n");
  fs.writeFileSync(inTarget(...workflow), "# mine\n");
  fs.rmSync(inTarget(...deleted));
  fs.rmSync(inTarget(".claude", "skills", "factory-po"), { recursive: true });
  printed = [];
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 3);
  assert.match(printed[1], /^CF615: You changed 6 Factory files.*Nothing was copied\.$/);
  assert.deepEqual(
    printed.slice(2, -1).map((line) => line.trim()),
    [DEV_SKILL, [".claude", "skills", "factory-po", "SKILL.md"], deleted, CLI_FILE, added, workflow]
      .map((parts) => path.join(...parts))
      .sort(),
  );
  assert.match(printed.at(-1), /--force/);
  assert.equal(read(inTarget(...CLI_FILE)), "# my fix\n");
  assert.ok(!fs.existsSync(inTarget(...deleted)));
});

test("should install and name the replaced files when the product changed them and --force is set", async () => {
  // Arrange
  await install(options());
  fs.writeFileSync(inTarget(...CLI_FILE), "# my fix\n");
  printed = [];
  const target = install;

  // Act
  const exitCode = await target(options({ force: true }));

  // Assert
  assert.equal(exitCode, 0);
  assert.equal(read(inTarget(...CLI_FILE)), read(PACKAGE_ROOT, "runtime", "celestia", "apps", "cli_app.py"));
  assert.ok(printed.includes(`--force replaced 1 Factory files you changed: ${path.join(...CLI_FILE)}.`));
});

test("should install when each change the product made is also in the new release", async (t) => {
  // Arrange
  const packageRoot = copyPackage();
  t.after(() => fs.rmSync(packageRoot, { recursive: true, force: true }));
  await install(options());
  fs.writeFileSync(inTarget(...CLI_FILE), "# the fix\n");
  fs.writeFileSync(path.join(packageRoot, "runtime", "celestia", "apps", "cli_app.py"), "# the fix\n");
  fs.writeFileSync(path.join(packageRoot, "runtime", "celestia", "apps", "hook_app.py"), "# newer\n");
  const target = install;

  // Act
  const exitCode = await target(options({ packageRoot }));

  // Assert
  assert.equal(exitCode, 0);
  assert.equal(read(inTarget(".factory-runtime", "celestia", "apps", "hook_app.py")), "# newer\n");
});

test("should ignore config edits, User files and tool caches when it looks for changed Factory files", async () => {
  // Arrange
  await install(options({ mainBranch: "trunk" }));
  const cache = inTarget(".factory-runtime", "celestia", "__pycache__");
  fs.mkdirSync(cache);
  fs.writeFileSync(path.join(cache, "a.pyc"), "x");
  fs.writeFileSync(inTarget(".factory-runtime", ".DS_Store"), "x");
  fs.writeFileSync(inTarget(".factory-runtime", "celestia", "loose.pyc"), "x");
  fs.mkdirSync(inTarget(".factory-runtime", ".ruff_cache"));
  fs.writeFileSync(inTarget(".factory-runtime", ".ruff_cache", "a"), "x");
  fs.writeFileSync(inTarget(".factory-runtime", "config", "profiles", "dev.toml"), "# mine\n");
  fs.writeFileSync(inTarget(".github", "workflows", "mine.yml"), "# mine\n");
  fs.writeFileSync(inTarget("_bmad", "custom", "mine.toml"), "# mine\n");
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 0);
});

for (const [condition, breakManifest] of [
  ["left no manifest", (file) => fs.rmSync(file)],
  ["left a manifest that does not read", (file) => fs.writeFileSync(file, "{")],
  ["left a manifest with no file list", (file) => fs.writeFileSync(file, "{}")],
]) {
  test(`should stop once, say it cannot tell and copy nothing when an older install ${condition}`, async () => {
    // Arrange
    await install(options());
    breakManifest(inTarget(...MANIFEST));
    fs.writeFileSync(inTarget(...CLI_FILE), "# older or mine\n");
    printed = [];
    const target = install;

    // Act
    const refused = await target(options());
    const kept = read(inTarget(...CLI_FILE));
    const forced = await target(options({ force: true }));
    const after = await target(options());

    // Assert
    assert.deepEqual([refused, forced, after], [3, 0, 0]);
    assert.match(printed[1], /^CF615: .* 1 files differ .*cannot tell.*Nothing was copied\.$/);
    assert.equal(kept, "# older or mine\n");
  });
}

test("should stop when VERSION is gone but the manifest shows a changed Factory file", async () => {
  // Arrange
  await install(options());
  fs.rmSync(inTarget(".factory-runtime", "VERSION"));
  fs.writeFileSync(inTarget(...CLI_FILE), "# my fix\n");
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 3);
  assert.equal(read(inTarget(...CLI_FILE)), "# my fix\n");
});

for (const [kind, makeLink] of [
  ["a link to a folder", (link) => fs.symlinkSync(homeRoot, link)],
  ["a link to nothing", (link) => fs.symlinkSync(path.join(homeRoot, "absent"), link)],
]) {
  test(`should list ${kind} the product added, and replace it when --force is set`, async () => {
    // Arrange
    await install(options());
    const link = path.join(".factory-runtime", "celestia", "linked");
    makeLink(inTarget(link));
    printed = [];
    const target = install;

    // Act
    const refused = await target(options());
    const listed = printed.includes(`  ${link}`);
    const forced = await target(options({ force: true }));

    // Assert
    assert.deepEqual([refused, listed, forced], [3, true, 0]);
    assert.equal(fs.lstatSync(inTarget(link), { throwIfNoEntry: false }), undefined);
    assert.ok(fs.existsSync(homeRoot));
  });
}

test("should record the hash of each written file and no config file when it installs", async () => {
  // Arrange
  const target = install;

  // Act
  await target(options({ mainBranch: "trunk" }));

  // Assert
  const { version, files } = JSON.parse(read(inTarget(...MANIFEST)));
  assert.equal(version, read(PACKAGE_ROOT, "runtime", "VERSION").trim());
  for (const [file, hash] of Object.entries(files)) {
    assert.equal(createHash("sha256").update(fs.readFileSync(inTarget(file))).digest("hex"), hash, file);
  }
  const written = listFiles(inTarget(".factory-runtime"))
    .map((file) => path.join(".factory-runtime", file))
    .filter((file) => fs.statSync(inTarget(file)).isFile());
  const config = path.join(".factory-runtime", "config") + path.sep;
  assert.deepEqual(
    Object.keys(files).filter((file) => file.startsWith(".factory-runtime")).sort(),
    written.filter((file) => !file.startsWith(config) && file !== path.join(...MANIFEST)).sort(),
  );
});

test("should use the preset only for factory.toml when quality.toml exists and factory.toml is absent", async () => {
  // Arrange
  await install(options());
  fs.writeFileSync(inTarget(...QUALITY_TOML), "# mine\n");
  fs.rmSync(inTarget(...FACTORY_TOML));
  const target = install;

  // Act
  const exitCode = await target(options({ askPreset: async () => "node" }));

  // Assert
  assert.equal(exitCode, 0);
  assert.equal(read(inTarget(...QUALITY_TOML)), "# mine\n");
  assert.match(read(inTarget(...FACTORY_TOML)), /^app_start_command = "npm run dev"/m);
  assert.match(read(inTarget(...FACTORY_TOML)), /^test_command = "npm test"/m);
  assert.ok(printed.includes("Stack preset node: wrote factory.toml."));
});

test("should write a default config file again when the User deleted it", async () => {
  // Arrange
  await install(options());
  const devProfile = inTarget(".factory-runtime", "config", "profiles", "dev.toml");
  fs.rmSync(devProfile);
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 0);
  assert.equal(read(devProfile), read(PACKAGE_ROOT, "runtime", "config", "profiles", "dev.toml"));
});

test("should print the check output, copy nothing and exit 3 with CF607 when the tool check fails", async () => {
  // Arrange
  const checkOutput = "tmux: found 3.5, minimum 3.6b, too old. Install: brew install tmux";
  const runToolCheck = async () => ({ exitCode: 3, output: checkOutput });
  const target = install;

  // Act
  const exitCode = await target(options({ runToolCheck }));

  // Assert
  assert.equal(exitCode, 3);
  assert.ok(printed.includes(checkOutput));
  assert.ok(printed.some((line) => line.startsWith("CF607")));
  assert.deepEqual(listFiles(targetRoot), []);
});

test("should name uv with its brew line, copy nothing and exit 3 with CF607 when uv is not on PATH", async () => {
  // Arrange
  const mockSpawn = () => ({ error: Object.assign(new Error("spawn uv ENOENT"), { code: "ENOENT" }) });
  const runToolCheck = async () => runToolCheckWithUv(PACKAGE_ROOT, mockSpawn);
  const target = install;

  // Act
  const exitCode = await target(options({ runToolCheck }));

  // Assert
  assert.equal(exitCode, 3);
  assert.ok(printed.some((line) => line.includes("uv: missing") && line.includes("brew install uv")));
  assert.ok(printed.some((line) => line.startsWith("CF607")));
  assert.deepEqual(listFiles(targetRoot), []);
});

test("should write the python quality.toml and app_start_command when the User picks python", async () => {
  // Arrange
  const askPreset = async () => "python";
  const target = install;

  // Act
  const exitCode = await target(options({ askPreset }));

  // Assert
  assert.equal(exitCode, 0);
  // No BMAD config: jscpd skips the folder that holds the default planning folder.
  const planning = readTomlString(read(PACKAGE_ROOT, "runtime", "config", "factory.toml"), "layout", "planning_artifacts");
  assert.equal(
    read(inTarget(".factory-runtime", "config", "quality.toml")),
    read(PACKAGE_ROOT, "installer", "presets", "python", "quality.toml").replace(
      "__OUTPUT_FOLDER__",
      path.posix.dirname(planning),
    ),
  );
  assert.match(read(inTarget(...FACTORY_TOML)), /^app_start_command = "uv run main.py"/m);
  assert.match(read(inTarget(...FACTORY_TOML)), /^test_command = "uv run pytest"/m);
});

const BMAD_CONFIG = `[core]
output_folder = "{project-root}/.ai-artifacts"

[modules.bmm]
planning_artifacts = "{project-root}/.ai-artifacts/planning-artifacts"
implementation_artifacts = '{project-root}/.ai-artifacts/implementation-artifacts'
`;

/** The globs after `--ignore` in a quality.toml jscpd command. */
function jscpdIgnores(qualityToml) {
  const match = /--ignore \\"([^"\\]*)\\"/.exec(qualityToml);
  assert.ok(match, "the duplication command names no --ignore list");
  return match[1].split(",");
}

function writeBmadConfig(text) {
  fs.mkdirSync(inTarget("_bmad"), { recursive: true });
  fs.writeFileSync(inTarget("_bmad", "config.toml"), text);
}

test("should seed the layout folders and the jscpd folder from the BMAD config when it is a new install", async () => {
  // Arrange
  writeBmadConfig(BMAD_CONFIG);
  const target = install;

  // Act
  const exitCode = await target(options({ stack: "python" }));

  // Assert
  assert.equal(exitCode, 0);
  const factoryToml = read(inTarget(...FACTORY_TOML));
  assert.equal(readTomlString(factoryToml, "layout", "planning_artifacts"), ".ai-artifacts/planning-artifacts");
  assert.equal(readTomlString(factoryToml, "layout", "implementation_artifacts"), ".ai-artifacts/implementation-artifacts");
  assert.equal(readTomlString(factoryToml, "layout", "specs"), ".ai-artifacts/specs");
  assert.ok(jscpdIgnores(read(inTarget(...QUALITY_TOML))).includes("**/.ai-artifacts/**"));
  assert.ok(printed.includes("Layout: planning_artifacts, implementation_artifacts, specs come from _bmad/config.toml."));
});

test("should keep the default and name it when the BMAD config holds no readable value for a folder", async () => {
  // Arrange
  writeBmadConfig('[core]\noutput_folder = "/abs/out"\n[modules.bmm]\nplanning_artifacts = "{project-root}/plan"\n');
  const template = read(PACKAGE_ROOT, "runtime", "config", "factory.toml");
  const target = install;

  // Act
  await target(options({ stack: "python" }));

  // Assert
  const factoryToml = read(inTarget(...FACTORY_TOML));
  assert.equal(readTomlString(factoryToml, "layout", "planning_artifacts"), "plan");
  assert.equal(readTomlString(factoryToml, "layout", "specs"), readTomlString(template, "layout", "specs"));
  assert.ok(
    printed.some(
      (line) =>
        line.startsWith("Layout: _bmad/config.toml gave no usable value for implementation_artifacts (not set), specs") &&
        line.includes(`specs = ${readTomlString(template, "layout", "specs")}`),
    ),
  );
  // A one-segment planning folder has the repo root as its parent, so jscpd skips the folder itself.
  assert.ok(jscpdIgnores(read(inTarget(...QUALITY_TOML))).includes("**/plan/**"));
});

for (const [value, why] of [
  ["{project-root}/../outside", "holds a .. part"],
  ["{project-root}/.", "the repo root"],
  ["{project-root}/.git/plan", "inside .git/"],
  ["{project-root}/_bmad/plan", "inside _bmad/"],
  ["{project-root}/.claude/plan", "inside .claude/"],
  ["{project-root}/.factory-runtime/plan", "inside .factory-runtime/"],
]) {
  test(`should keep the default and say why when the BMAD planning folder is ${value}`, async () => {
    // Arrange
    writeBmadConfig(`[modules.bmm]\nplanning_artifacts = "${value}"\n`);
    const template = read(PACKAGE_ROOT, "runtime", "config", "factory.toml");
    const target = install;

    // Act
    await target(options({ stack: "python" }));

    // Assert
    const planning = readTomlString(template, "layout", "planning_artifacts");
    assert.equal(readTomlString(read(inTarget(...FACTORY_TOML)), "layout", "planning_artifacts"), planning);
    assert.ok(printed.some((line) => line.includes(`planning_artifacts (${why})`)), printed.join("\n"));
    assert.ok(jscpdIgnores(read(inTarget(...QUALITY_TOML))).includes(`**/${path.posix.dirname(planning)}/**`));
  });
}

test("should keep the defaults and say so when the product has no BMAD config", async () => {
  // Arrange
  const template = read(PACKAGE_ROOT, "runtime", "config", "factory.toml");
  const target = install;

  // Act
  await target(options());

  // Assert
  assert.equal(
    readTomlString(read(inTarget(...FACTORY_TOML)), "layout", "planning_artifacts"),
    readTomlString(template, "layout", "planning_artifacts"),
  );
  assert.ok(printed.some((line) => line.startsWith("Layout: no _bmad/config.toml, so factory.toml keeps the defaults")));
});

test("should leave an existing factory.toml and its layout alone when the product is installed again", async () => {
  // Arrange
  await install(options());
  const kept = read(inTarget(...FACTORY_TOML)).replace(/^specs = .*$/m, 'specs = "docs/specs"');
  fs.writeFileSync(inTarget(...FACTORY_TOML), kept);
  writeBmadConfig(BMAD_CONFIG);
  const target = install;

  // Act
  await target(options());

  // Assert
  assert.equal(read(inTarget(...FACTORY_TOML)), kept);
});

test("should let the Operations Director merge Proposals when the product is installed the first time", async () => {
  // Arrange
  const target = install;

  // Act
  await target(options());

  // Assert
  assert.match(read(inTarget(...FACTORY_TOML)), /^director_merges_proposals = true /m);
});

test("should keep the merge switch off when a product that set it to false is installed again", async () => {
  // Arrange
  await install(options());
  const shipped = read(inTarget(...FACTORY_TOML));
  const off = shipped.replace(/^director_merges_proposals = true/m, "director_merges_proposals = false");
  fs.writeFileSync(inTarget(...FACTORY_TOML), off);
  const target = install;

  // Act
  await target(options());

  // Assert
  assert.match(read(inTarget(...FACTORY_TOML)), /^director_merges_proposals = false /m);
});

test("should write the other preset when stdin is not a terminal and no --stack is given", async () => {
  // Arrange
  const pipedStdin = { isTTY: false };
  const askPreset = () => askPresetOn(pipedStdin, process.stdout);
  const target = install;

  // Act
  const exitCode = await target(options({ askPreset }));

  // Assert
  assert.equal(exitCode, 0);
  assert.equal(
    read(inTarget(".factory-runtime", "config", "quality.toml")),
    read(PACKAGE_ROOT, "installer", "presets", "other", "quality.toml"),
  );
  assert.match(read(inTarget(...FACTORY_TOML)), /^app_start_command = ""/m);
  assert.match(read(inTarget(...FACTORY_TOML)), /^test_command = ""/m);
});

test("should name the valid presets, copy nothing and exit 2 with CF101 when --stack is unknown", async () => {
  // Arrange
  let toolCheckRan = false;
  const runToolCheck = async () => {
    toolCheckRan = true;
    return { exitCode: 0, output: "" };
  };
  const target = install;

  // Act
  const exitCode = await target(options({ runToolCheck, stack: "rust" }));

  // Assert
  assert.equal(exitCode, 2);
  assert.ok(printed.some((line) => line.startsWith("CF101") && line.includes("node, python, go, other")));
  assert.equal(toolCheckRan, false);
  assert.deepEqual(listFiles(targetRoot), []);
});

const WORKFLOW = [".github", "workflows", "factory-quality.yml"];

test("should name the branch in the workflow and factory.toml when --main-branch is given", async () => {
  // Arrange
  const target = install;

  // Act
  const exitCode = await target(options({ mainBranch: "idea/x" }));

  // Assert
  assert.equal(exitCode, 0);
  const workflow = read(inTarget(...WORKFLOW));
  assert.match(workflow, /branches: \["idea\/x", staging\]/);
  assert.match(workflow, /git merge-base origin\/idea\/x HEAD/);
  assert.doesNotMatch(workflow, /__MAIN_BRANCH__|origin\/main\b|"main"/);
  assert.match(read(inTarget(...FACTORY_TOML)), /^main_branch = "idea\/x" +# /m);
});

test("should name main in the workflow and factory.toml when no branch is given", async () => {
  // Arrange
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 0);
  assert.match(read(inTarget(...WORKFLOW)), /branches: \["main", staging\]/);
  assert.match(read(inTarget(...FACTORY_TOML)), /^main_branch = "main" +# /m);
});

test("should keep factory.toml and use its main_branch in the workflow when installing again", async () => {
  // Arrange
  await install(options({ mainBranch: "idea/x" }));
  printed = [];
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 0);
  assert.match(read(inTarget(...WORKFLOW)), /branches: \["idea\/x", staging\]/);
  assert.match(read(inTarget(...FACTORY_TOML)), /^main_branch = "idea\/x"/m);
});

test("should copy nothing and exit 2 naming both branches when --main-branch differs from factory.toml", async () => {
  // Arrange
  await install(options());
  const cliApp = inTarget(".factory-runtime", "celestia", "apps", "cli_app.py");
  fs.writeFileSync(cliApp, "# changed\n");
  const workflow = read(inTarget(...WORKFLOW));
  printed = [];
  const target = install;

  // Act
  const exitCode = await target(options({ mainBranch: "idea/x" }));

  // Assert
  assert.equal(exitCode, 2);
  assert.ok(
    printed.some(
      (line) =>
        line.startsWith('CF101: --main-branch "idea/x" differs from main_branch "main" in factory.toml') &&
        line.includes("change main_branch in factory.toml first"),
    ),
  );
  assert.equal(read(inTarget(...WORKFLOW)), workflow);
  assert.equal(read(cliApp), "# changed\n");
});

test("should copy nothing and exit 2 with CF608 when factory.toml sets a Factory branch as main_branch", async () => {
  // Arrange
  await install(options());
  const factoryToml = inTarget(...FACTORY_TOML);
  fs.writeFileSync(factoryToml, read(factoryToml).replace(/^main_branch = "main"/m, 'main_branch = "staging"'));
  const workflow = read(inTarget(...WORKFLOW));
  printed = [];
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 2);
  assert.ok(printed.some((line) => line.startsWith('CF608: factory.toml: main_branch: "staging" is a Factory branch')));
  assert.equal(read(inTarget(...WORKFLOW)), workflow);
});

for (const line of ["main_branch = 'idea/x'", '  main_branch = "idea/x"']) {
  test(`should name the branch in the workflow when factory.toml holds ${line}`, async () => {
    // Arrange
    await install(options());
    const factoryToml = inTarget(...FACTORY_TOML);
    fs.writeFileSync(factoryToml, read(factoryToml).replace(/^main_branch = "main"/m, line));
    const target = install;

    // Act
    const exitCode = await target(options());

    // Assert
    assert.equal(exitCode, 0);
    assert.match(read(inTarget(...WORKFLOW)), /branches: \["idea\/x", staging\]/);
  });
}

for (const name of [
  "",
  "-x",
  "a..b",
  "a b",
  "a//b",
  "/a",
  "a/",
  ".hidden",
  "a/.b",
  "a.",
  "a.lock",
  "a.lock/b",
  "a~1",
  "a:b",
  "a@{1}",
  "HEAD",
  "head",
  "HEAD/x",
  "staging",
  "Staging",
  "staging/x",
  "factory/state",
  "Factory/State",
  "factory/state/x",
  "factory",
  "story",
  "story/1-2-a",
  "setup",
  "setup/a",
  "plan",
  "plan/a",
  "PLAN/x",
  "retro",
  "retro/a",
  "blueprint",
  "blueprint/a",
  "proposal",
  "proposal/a",
  "wiki",
  "wiki/2026-12-18",
]) {
  test(`should copy nothing and exit 2 with CF101 when --main-branch is "${name}"`, async () => {
    // Arrange
    const target = install;

    // Act
    const exitCode = await target(options({ mainBranch: name }));

    // Assert
    assert.equal(exitCode, 2);
    assert.ok(printed.some((line) => line.startsWith("CF101: --main-branch: ")));
    assert.deepEqual(listFiles(targetRoot), []);
  });
}

for (const name of ["main", "idea/x", "Main", "planning", "factory-x", "stagingx"]) {
  test(`should accept "${name}" as the main branch`, () => {
    // Arrange
    const target = mainBranchProblem;

    // Act
    const problem = target(name);

    // Assert
    assert.equal(problem, null);
  });
}

test("should print the usage line and exit 2 with CF101 when the command is unknown", () => {
  // Arrange
  const argv = [CLI, "foo"];
  const target = () => spawnSync(process.execPath, argv, { cwd: targetRoot, encoding: "utf8" });

  // Act
  const result = target();

  // Assert
  assert.equal(result.status, 2);
  assert.match(result.stdout, /CF101/);
  assert.match(result.stdout, /Usage: npx celestia-factory install/);
  assert.deepEqual(listFiles(targetRoot), []);
});

test("should run the Story 1.1 check through uv and pass its exit code and output when uv runs", () => {
  // Arrange
  const calls = [];
  const mockSpawn = (command, argv) => {
    calls.push([command, argv]);
    return calls.length === 1 ? { status: 3, stdout: "x\n" } : { status: 0, stdout: "ok\n" };
  };
  const target = () => runToolCheckWithUv(PACKAGE_ROOT, mockSpawn);

  // Act
  const refused = target();
  const passed = target();

  // Assert
  const cliApp = path.join(PACKAGE_ROOT, "runtime", "celestia", "apps", "cli_app.py");
  assert.deepEqual(calls[0], [
    "uv",
    ["run", "--no-project", cliApp, "install-check", "--tools-only"],
  ]);
  assert.ok(fs.existsSync(cliApp));
  assert.deepEqual(refused, { exitCode: 3, output: "x" });
  assert.equal(passed.exitCode, 0);
});

test("should run the demo setup with --tools-only and skip the BMAD step on a repeat", () => {
  // Arrange
  const scratch = fs.mkdtempSync(path.join(os.tmpdir(), "celestia-demo-"));
  const home = path.join(scratch, "home");
  const repo = path.join(scratch, "linklet-demo");
  const bin = path.join(scratch, "bin");
  const npxLog = path.join(scratch, "npx.log");
  const celestiaLog = path.join(scratch, "celestia.log");
  fs.mkdirSync(home);
  fs.mkdirSync(repo);
  fs.mkdirSync(bin);
  spawnSync("git", ["init", "-q", "-b", "main"], { cwd: repo });
  spawnSync("git", ["remote", "add", "origin", "git@github.com:acme/linklet.git"], { cwd: repo });
  const npx = path.join(bin, "npx");
  fs.writeFileSync(
    npx,
    [
      "#!/bin/sh",
      'echo "$@" >> "$NPX_LOG"',
      'if [ "$1" = "celestia-factory" ]; then',
      '  mkdir -p "$HOME/.celestia/acme-linklet/bin"',
      '  printf \'#!/bin/sh\\necho "$@" >> "$CELESTIA_LOG"\\nexit 0\\n\' > "$HOME/.celestia/acme-linklet/bin/celestia"',
      '  chmod +x "$HOME/.celestia/acme-linklet/bin/celestia"',
      "fi",
      "exit 0",
      "",
    ].join("\n"),
  );
  fs.chmodSync(npx, 0o755);
  const env = {
    ...process.env,
    HOME: home,
    DEMO_REPO: repo,
    PATH: `${bin}${path.delimiter}${process.env.PATH}`,
    NPX_LOG: npxLog,
    CELESTIA_LOG: celestiaLog,
  };
  const setup = path.join(PACKAGE_ROOT, "docs", "demo", "setup.sh");

  // Act
  const first = spawnSync("sh", [setup], { cwd: scratch, env, encoding: "utf8" });
  fs.mkdirSync(path.join(repo, "_bmad"));
  const second = spawnSync("sh", [setup], { cwd: scratch, env, encoding: "utf8" });

  // Assert
  assert.equal(first.status, 0);
  assert.equal(second.status, 0);
  assert.ok(fs.readFileSync(celestiaLog, "utf8").includes("install-check --tools-only"));
  assert.ok(first.stdout.includes("npx bmad-method@6.12.4 install"));
  assert.ok(!second.stdout.includes("npx bmad-method@6.12.4 install"));
  fs.rmSync(scratch, { recursive: true, force: true });
});

for (const [condition, spawnResult] of [
  ["the tool check is killed", { status: null, signal: "SIGKILL" }],
  ["uv cannot be started", { error: Object.assign(new Error("spawn uv EACCES"), { code: "EACCES" }) }],
]) {
  test(`should copy nothing and exit 1 with CF999 when ${condition}`, async () => {
    // Arrange
    const runToolCheck = async () => runToolCheckWithUv(PACKAGE_ROOT, () => spawnResult);
    const target = install;

    // Act
    const exitCode = await target(options({ runToolCheck }));

    // Assert
    assert.equal(exitCode, 1);
    assert.ok(printed.some((line) => line.startsWith("CF999")));
    assert.deepEqual(listFiles(targetRoot), []);
  });
}

for (const [argv, expected] of [
  [["install", "--stack", "rust"], /node, python, go, other/],
  [["install", "--stak", "x"], /Usage: npx celestia-factory install/],
  [["install", "--main-branch", "staging"], /--main-branch: "staging" is a Factory branch/],
]) {
  test(`should exit 2 with CF101 and copy nothing when the CLI gets ${argv.join(" ")}`, () => {
    // Arrange
    const target = () => spawnSync(process.execPath, [CLI, ...argv], { cwd: targetRoot, encoding: "utf8" });

    // Act
    const result = target();

    // Assert
    assert.equal(result.status, 2);
    assert.match(result.stdout, /CF101/);
    assert.match(result.stdout, expected);
    assert.deepEqual(listFiles(targetRoot), []);
  });
}

for (const [typed, expected] of [
  ["rust\npython\n", "python"],
  ["\n", "other"],
]) {
  test(`should return ${expected} when the User types ${JSON.stringify(typed)} on a terminal`, async () => {
    // Arrange
    const input = Object.assign(new PassThrough(), { isTTY: true });
    const output = new PassThrough();
    input.end(typed);
    const target = askPresetOn;

    // Act
    const preset = await target(input, output);

    // Assert
    assert.equal(preset, expected);
  });
}

test("should pack the Factory trees and presets but no test files when npm packs the package", () => {
  // Arrange
  const argv = ["pack", "--dry-run", "--json"];
  const target = () => spawnSync("npm", argv, { cwd: PACKAGE_ROOT, encoding: "utf8" });

  // Act
  const result = target();

  // Assert
  assert.equal(result.status, 0, result.stderr);
  const packed = JSON.parse(result.stdout)[0].files.map((file) => file.path);
  for (const [source] of TREES) assert.ok(packed.some((file) => file.startsWith(`${source}/`)), source);
  assert.ok(packed.includes("installer/presets/stacks.json"));
  for (const stack of STACK_PRESETS) {
    assert.ok(packed.includes(`installer/presets/${stack}/quality.toml`), stack);
  }
  assert.deepEqual(
    packed.filter((file) => /(^|\/)(test_[^/]*|conftest\.py)$/.test(file)),
    [],
  );
});

function guardEntries() {
  const settings = JSON.parse(read(inTarget(".claude", "settings.json")));
  return settings.hooks.SessionStart;
}

test("should add the session guard to .claude/settings.json when the User has no settings file", async () => {
  // Arrange
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 0);
  assert.deepEqual(guardEntries(), [GUARD_ENTRY]);
  assert.ok(GUARD_COMMAND.includes('"$HOME/.celestia/bin/celestia-guard"'));
});

test("should keep every key the User has when .claude/settings.json exists", async () => {
  // Arrange
  const settingsFile = inTarget(".claude", "settings.json");
  fs.mkdirSync(path.dirname(settingsFile), { recursive: true });
  const mine = {
    permissions: { deny: ["Read(./.env)"] },
    hooks: { PreToolUse: [{ matcher: "Bash", hooks: [{ type: "command", command: "./mine.sh" }] }] },
  };
  fs.writeFileSync(settingsFile, JSON.stringify(mine));
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  const settings = JSON.parse(read(settingsFile));
  assert.equal(exitCode, 0);
  assert.deepEqual(settings.permissions, mine.permissions);
  assert.deepEqual(settings.hooks.PreToolUse, mine.hooks.PreToolUse);
  assert.deepEqual(settings.hooks.SessionStart, [GUARD_ENTRY]);
});

test("should not add the guard twice when the User installs again", async () => {
  // Arrange
  await install(options());
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 0);
  assert.deepEqual(guardEntries(), [GUARD_ENTRY]);
});

test("should keep .claude/settings.json as it is when it is not a JSON object", async () => {
  // Arrange
  const settingsFile = inTarget(".claude", "settings.json");
  fs.mkdirSync(path.dirname(settingsFile), { recursive: true });
  fs.writeFileSync(settingsFile, "{ not json");
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 0);
  assert.equal(read(settingsFile), "{ not json");
  assert.ok(printed.some((line) => line.startsWith("Kept .claude/settings.json as it is")));
});

test("should keep a SessionStart entry the User has and append the guard after it", async () => {
  // Arrange
  const settingsFile = inTarget(".claude", "settings.json");
  fs.mkdirSync(path.dirname(settingsFile), { recursive: true });
  const mine = { hooks: [{ type: "command", command: "./mine.sh", timeout: 1 }] };
  fs.writeFileSync(settingsFile, JSON.stringify({ hooks: { SessionStart: [mine] } }));
  const target = install;

  // Act
  const exitCode = await target(options());

  // Assert
  assert.equal(exitCode, 0);
  assert.deepEqual(guardEntries(), [mine, GUARD_ENTRY]);
  assert.ok(!fs.existsSync(`${settingsFile}.tmp`));
});

test("should create the .claude folder when the guard entry is the first file there", (t) => {
  // Arrange
  const targetRoot = fs.mkdtempSync(path.join(os.tmpdir(), "celestia-guard-"));
  t.after(() => fs.rmSync(targetRoot, { recursive: true, force: true }));

  // Act
  const kept = mergeGuardHook(targetRoot);

  // Assert
  assert.equal(kept, undefined);
  assert.deepEqual(
    JSON.parse(fs.readFileSync(path.join(targetRoot, ".claude", "settings.json"), "utf8")).hooks.SessionStart,
    [GUARD_ENTRY],
  );
});

const UV = "/opt/homebrew/bin/uv";
const CLI_APP = [".factory-runtime", "celestia", "apps", "cli_app.py"];

function runFromRepoLine() {
  return `uv run --no-project ${path.join(targetRoot, ...CLI_APP)} <command>`;
}

for (const url of [
  "git@github.com:acme/shop.git",
  "https://github.com/acme/shop",
  "https://github.com/acme/shop.git",
  "ssh://git@github.com/acme/shop.git",
]) {
  test(`should write the 0755 bin/celestia shim when the origin is ${url}`, () => {
    // Arrange
    const shim = path.join(homeRoot, "acme-shop", "bin", "celestia");
    const target = writeCliShim;
    const app = path.join(targetRoot, ...CLI_APP);

    // Act
    const line = target({ targetRoot, homeRoot, gitRemote: () => url, findUv: () => UV });

    // Assert
    assert.equal(line, `celestia: wrote ${shim}.`);
    assert.equal(fs.readFileSync(shim, "utf8"), `#!/bin/sh\nexec ${UV} run --no-project ${app} "$@"\n`);
    assert.equal(fs.statSync(shim).mode & 0o777, 0o755);
  });
}

test("should quote the uv and repo paths in the shim when either path holds a space", () => {
  // Arrange
  const spacedRepo = path.join(targetRoot, "my repo");
  fs.mkdirSync(spacedRepo);
  const spacedUv = path.join(targetRoot, "my tools", "uv");
  const shim = path.join(homeRoot, "acme-shop", "bin", "celestia");
  const target = writeCliShim;

  // Act
  const line = target({
    targetRoot: spacedRepo,
    homeRoot,
    gitRemote: () => "git@github.com:acme/shop.git",
    findUv: () => spacedUv,
  });

  // Assert
  assert.equal(line, `celestia: wrote ${shim}.`);
  assert.equal(
    fs.readFileSync(shim, "utf8"),
    `#!/bin/sh\nexec '${spacedUv}' run --no-project '${path.join(spacedRepo, ...CLI_APP)}' "$@"\n`,
  );
});

test("should write no shim and name the command to run from the repo when the repo has no origin remote", async () => {
  // Arrange
  const target = install;

  // Act
  const exitCode = await target(options({ findUv: () => UV }));

  // Assert
  assert.equal(exitCode, 0);
  assert.deepEqual(listFiles(homeRoot), []);
  assert.ok(printed.some((line) => line.includes("the origin remote is not github.com/<owner>/<name>")));
  assert.ok(printed.some((line) => line.endsWith(runFromRepoLine())));
});

test("should write no shim when the origin is not a github.com owner/name remote", async () => {
  // Arrange
  const target = install;
  const gitRemote = () => "git@gitlab.com:acme/shop.git";

  // Act
  const exitCode = await target(options({ gitRemote, findUv: () => UV }));

  // Assert
  assert.equal(exitCode, 0);
  assert.deepEqual(listFiles(homeRoot), []);
  assert.ok(printed.some((line) => line.endsWith(runFromRepoLine())));
});

test("should write no shim and keep installing when uv is not on PATH", async () => {
  // Arrange
  const target = install;
  const gitRemote = () => "git@github.com:acme/shop.git";

  // Act
  const exitCode = await target(options({ gitRemote }));

  // Assert
  assert.equal(exitCode, 0);
  assert.deepEqual(listFiles(homeRoot), []);
  assert.ok(printed.some((line) => line.includes("uv is not on PATH") && line.includes("brew install uv")));
  assert.ok(fs.existsSync(inTarget(...CLI_APP)));
});

test("should read the origin remote of the target repo with git when the installer runs", async () => {
  // Arrange
  spawnSync("git", ["init", "-q"], { cwd: targetRoot });
  spawnSync("git", ["remote", "add", "origin", "git@github.com:acme/shop.git"], { cwd: targetRoot });
  const target = install;

  // Act
  const exitCode = await target(options({ gitRemote: undefined, findUv: () => UV }));

  // Assert
  assert.equal(exitCode, 0);
  assert.ok(fs.existsSync(path.join(homeRoot, "acme-shop", "bin", "celestia")));
});

test("should return null when a remote is not a github.com owner/name URL", () => {
  // Arrange
  const urls = ["git@gitlab.com:acme/shop.git", "https://github.com/acme/shop/tree/main", "/srv/shop.git", ""];
  const target = repoSlug;

  // Act
  const slugs = urls.map((url) => target(url));

  // Assert
  assert.deepEqual(slugs, [null, null, null, null]);
});

test("should write the host as github.com when the remote uses an SSH alias of github.com", () => {
  // Arrange
  const remotes = ["git@work.github.com:acme/shop.git", "ssh://git@work.github.com/acme/shop.git"];
  const asked = [];
  const hostName = (host) => {
    asked.push(host);
    return asked.length === 1 ? "github.com" : "ssh.github.com";
  };
  const target = resolveSshAlias;

  // Act
  const resolved = remotes.map((url) => target(url, hostName));

  // Assert
  assert.deepEqual(resolved, ["git@github.com:acme/shop.git", "ssh://git@github.com/acme/shop.git"]);
  assert.deepEqual(asked, ["work.github.com", "work.github.com"]);
  assert.deepEqual(resolved.map(repoSlug), ["acme-shop", "acme-shop"]);
});

test("should keep the remote as it is when it is no SSH alias of github.com", () => {
  // Arrange
  const remotes = [
    "git@work.example.com:acme/shop.git",
    "git@github.com:acme/shop.git",
    "https://user@work.github.com/acme/shop.git",
    "git@-oProxyCommand=x:acme/shop.git",
  ];
  const asked = [];
  const hostName = (host) => {
    asked.push(host);
    return host === "work.example.com" ? "gitlab.com" : "github.com";
  };
  const target = resolveSshAlias;

  // Act
  const resolved = remotes.map((url) => target(url, hostName));

  // Assert
  assert.deepEqual(resolved, remotes);
  assert.deepEqual(asked, ["work.example.com"]);
});

test("should read the HostName of a host from ssh -G, and null when ssh fails", () => {
  // Arrange
  const calls = [];
  const answers = [
    { status: 0, stdout: "user git\ncanonicalizehostname false\nhostname ssh.github.com\n" },
    { status: 255, stdout: "" },
    { error: new Error("spawnSync ssh ENOENT"), status: null, stdout: "" },
  ];
  const run = (command, args, options) => {
    calls.push([command, args, options.timeout]);
    return answers.shift();
  };
  const target = sshHostName;

  // Act
  const names = ["work.github.com", "work.github.com", "work.github.com"].map((host) => target(host, run));

  // Assert
  assert.deepEqual(names, ["ssh.github.com", null, null]);
  assert.deepEqual(calls[0], ["ssh", ["-G", "work.github.com"], 10_000]);
});

test("should keep the remote as it is when ssh -G gives no HostName", () => {
  // Arrange
  const remote = "git@work.github.com:acme/shop.git";
  const target = resolveSshAlias;

  // Act
  const resolved = target(remote, () => null);

  // Assert
  assert.equal(resolved, remote);
});

test("should return the absolute path of a tool on PATH only when that file is executable", (t) => {
  // Arrange
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "celestia-path-"));
  t.after(() => fs.rmSync(folder, { recursive: true, force: true }));
  const executable = path.join(folder, "uv");
  fs.writeFileSync(executable, "#!/bin/sh\n");
  fs.chmodSync(executable, 0o755);
  fs.writeFileSync(path.join(folder, "gh"), "not executable\n");
  const target = findExecutable;

  // Act
  const found = target("uv", folder);
  const missing = target("gh", folder);
  const absent = target("claude", "");

  // Assert
  assert.equal(found, executable);
  assert.equal(missing, null);
  assert.equal(absent, null);
});

test("should print one line and leave CODEOWNERS alone when it gives every file to an owner", async () => {
  // Arrange
  const text = "# owners\n* @octocat @acme/web # everyone\n/docs/ @hubot\n";
  fs.mkdirSync(inTarget(".github"), { recursive: true });
  fs.writeFileSync(inTarget(".github", "CODEOWNERS"), text);

  // Act
  await install(options());

  // Assert
  const notes = printed.filter((line) => line.includes("CODEOWNERS"));
  assert.equal(notes.length, 1);
  assert.match(notes[0], /^\.github\/CODEOWNERS gives every file to @octocat @acme\/web, so GitHub asks/);
  assert.match(notes[0], /Remove that line/);
  assert.equal(fs.readFileSync(inTarget(".github", "CODEOWNERS"), "utf8"), text);
});

for (const [name, files] of [
  ["there is no CODEOWNERS file", {}],
  ["it names folders only", { CODEOWNERS: "/src/ @octocat\n*.md @octocat\n" }],
  ["the * line has no owner", { CODEOWNERS: "* @octocat\n*\n" }],
  ["the * line is a comment", { CODEOWNERS: "# * @octocat\n" }],
  ["GitHub reads another file first", { ".github/CODEOWNERS": "/src/ @octocat\n", CODEOWNERS: "* @octocat\n" }],
]) {
  test(`should find no owner of every file when ${name}`, () => {
    // Arrange
    for (const [file, text] of Object.entries(files)) {
      fs.mkdirSync(path.dirname(inTarget(file)), { recursive: true });
      fs.writeFileSync(inTarget(file), text);
    }

    // Act
    const note = codeOwnersNote(targetRoot);

    // Assert
    assert.equal(note, null);
  });
}
