import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import readline from "node:readline/promises";

export const STACK_PRESETS = ["node", "python", "go", "other"];

export const EXIT_OK = 0;
export const EXIT_FAILED = 1;
export const EXIT_INVALID = 2;
export const EXIT_REFUSED = 3;

export const TREES = [
  ["runtime", ".factory-runtime"],
  ["skills", ".claude/skills"],
  ["bmad-custom", "_bmad/custom"],
  ["workflows", ".github/workflows"],
];
const RUNTIME_DIRECTORY = ".factory-runtime";
const CONFIG_DIRECTORY = path.join(RUNTIME_DIRECTORY, "config");
const VERSION_FILE = path.join(RUNTIME_DIRECTORY, "VERSION");
const MANIFEST_FILE = path.join(RUNTIME_DIRECTORY, "MANIFEST.json");
const QUALITY_FILE = path.join(CONFIG_DIRECTORY, "quality.toml");
const FACTORY_FILE = path.join(CONFIG_DIRECTORY, "factory.toml");
const CLAUDE_SETTINGS = path.join(".claude", "settings.json");
const QUALITY_WORKFLOW = path.join(".github", "workflows", "factory-quality.yml");
const MAIN_BRANCH_PLACEHOLDER = /__MAIN_BRANCH__/g;
const OUTPUT_FOLDER_PLACEHOLDER = /__OUTPUT_FOLDER__/g;
const BMAD_CONFIG = path.join("_bmad", "config.toml");
const PROJECT_ROOT_PREFIX = "{project-root}/";
export const LAYOUT_FOLDERS = ["planning_artifacts", "implementation_artifacts", "specs"];
export const DEFAULT_MAIN_BRANCH = "main";
const CLI_APP = path.join(RUNTIME_DIRECTORY, "celestia", "apps", "cli_app.py");
const CLI_SHIM = "celestia";
const SKIPPED_NAMES = new Set(["__pycache__", "conftest.py", ".gitkeep"]);
// Files a tool leaves in an installed folder; nobody loses work when an install removes them.
const GENERATED_NAMES = new Set(["__pycache__", ".DS_Store", ".ruff_cache", ".pytest_cache", ".mypy_cache"]);

/** The guard allows a session outside a Factory worktree, and ends one inside it without the marker. */
export const GUARD_COMMAND =
  "sh -c 'f=\"$HOME/.celestia/bin/celestia-guard\"; [ -x \"$f\" ] && exec \"$f\" session-start || exit 0'";
export const GUARD_ENTRY = { hooks: [{ type: "command", command: GUARD_COMMAND, timeout: 10 }] };

export const ITERM_ADVICE =
  'iTerm2: in Settings → General → tmux, set "When attaching, restore windows as" to ' +
  '"Tabs in the attaching window". The Factory view then shows one tab per Agent.';

/**
 * Install the Factory trees from packageRoot into targetRoot and return the exit code.
 * Factory-owned folders are replaced, so a file a new version removes is gone. Files under
 * .factory-runtime/config/ are written only when absent, so the User's config survives a re-install.
 * An install that would delete a change the product made to a Factory file stops first, unless `force` is set.
 */
export async function install({
  packageRoot,
  targetRoot,
  runToolCheck,
  askPreset,
  stack,
  mainBranch,
  force = false,
  print,
  homeRoot = path.join(os.homedir(), ".celestia"),
  gitRemote = () => originUrl(targetRoot),
  findUv = () => findExecutable("uv"),
}) {
  if (stack !== undefined && !STACK_PRESETS.includes(stack)) {
    print(`CF101: --stack must be one of ${STACK_PRESETS.join(", ")}; got "${stack}". Nothing was copied.`);
    return EXIT_INVALID;
  }

  const factoryPath = path.join(targetRoot, FACTORY_FILE);
  // The branch a kept factory.toml runs on; a file without the key runs on the default.
  const configuredBranch = fs.existsSync(factoryPath)
    ? (readMainBranch(fs.readFileSync(factoryPath, "utf8")) ?? DEFAULT_MAIN_BRANCH)
    : null;
  if (mainBranch !== undefined) {
    const problem = mainBranchProblem(mainBranch);
    if (problem !== null) {
      print(`CF101: --main-branch: ${problem}. Nothing was copied.`);
      return EXIT_INVALID;
    }
    if (configuredBranch !== null && configuredBranch !== mainBranch) {
      print(
        `CF101: --main-branch "${mainBranch}" differs from main_branch "${configuredBranch}" in factory.toml; ` +
          "change main_branch in factory.toml first, then install again. Nothing was copied.",
      );
      return EXIT_INVALID;
    }
  } else if (configuredBranch !== null) {
    const problem = mainBranchProblem(configuredBranch);
    if (problem !== null) {
      print(`CF608: factory.toml: main_branch: ${problem}. Nothing was copied.`);
      return EXIT_INVALID;
    }
  }
  const branch = mainBranch ?? configuredBranch ?? DEFAULT_MAIN_BRANCH;

  const check = await runToolCheck();
  if (check.output) print(check.output);
  if (check.exitCode === EXIT_REFUSED) {
    print("CF607: Install stopped: the tool check did not pass. Nothing was copied.");
    return EXIT_REFUSED;
  }
  if (check.exitCode !== EXIT_OK) {
    print("CF999: Install stopped: the tool check did not finish. Nothing was copied.");
    return EXIT_FAILED;
  }

  const firstInstall = !fs.existsSync(path.join(targetRoot, VERSION_FILE));
  const release = releaseHashes(packageRoot, branch);
  // An interrupted install can leave the manifest without VERSION, so either file means a Factory is here.
  const installed = !firstInstall || fs.existsSync(path.join(targetRoot, MANIFEST_FILE));
  const local = installed ? localChanges(packageRoot, targetRoot, release) : { recorded: true, files: [] };
  if (local.files.length > 0 && !force) {
    for (const line of localChangesRefusal(local)) print(line);
    return EXIT_REFUSED;
  }
  const qualityPath = path.join(targetRoot, QUALITY_FILE);
  const writeQuality = !fs.existsSync(qualityPath);
  const writeFactory = !fs.existsSync(factoryPath);
  const preset = writeQuality || writeFactory ? (stack ?? (await askPreset())) : undefined;

  removeFactoryOwned(packageRoot, targetRoot);
  const kept = [];
  for (const [source, destination] of TREES) {
    copyTree(path.join(packageRoot, source), path.join(targetRoot, destination), targetRoot, kept);
  }
  const presets = path.join(packageRoot, "installer", "presets");
  const template = fs.readFileSync(path.join(packageRoot, "runtime", "config", "factory.toml"), "utf8");
  const layout = seedLayout(targetRoot, template);
  if (writeFactory) {
    const { app_start_command, test_command } = JSON.parse(
      fs.readFileSync(path.join(presets, "stacks.json"), "utf8"),
    )[preset];
    // A TOML basic string accepts every JSON string escape, so JSON.stringify writes a valid TOML value.
    const factoryToml = fs
      .readFileSync(factoryPath, "utf8")
      .replace(/^app_start_command = "" */m, (line) =>
        `app_start_command = ${JSON.stringify(app_start_command)} `.padEnd(line.length),
      )
      .replace(/^test_command = "" */m, (line) => `test_command = ${JSON.stringify(test_command)} `.padEnd(line.length))
      .replace(/^main_branch = "main" */m, (line) => `main_branch = ${JSON.stringify(branch)} `.padEnd(line.length));
    fs.writeFileSync(factoryPath, withLayoutFolders(factoryToml, layout.folders));
  }
  if (writeQuality) {
    // Read after the seed, so jscpd skips the folder this factory.toml names.
    const planning =
      readTomlString(fs.readFileSync(factoryPath, "utf8"), "layout", "planning_artifacts") ??
      readTomlString(template, "layout", "planning_artifacts");
    const qualityToml = fs.readFileSync(path.join(presets, preset, "quality.toml"), "utf8");
    fs.writeFileSync(qualityPath, qualityToml.replace(OUTPUT_FOLDER_PLACEHOLDER, jscpdFolder(layout.outputFolder, planning)));
  }
  const workflowPath = path.join(targetRoot, QUALITY_WORKFLOW);
  fs.writeFileSync(workflowPath, fs.readFileSync(workflowPath, "utf8").replace(MAIN_BRANCH_PLACEHOLDER, branch));

  const version = fs.readFileSync(path.join(targetRoot, VERSION_FILE), "utf8").trim();
  writeManifest(targetRoot, version, release);
  const guard = mergeGuardHook(targetRoot);
  const shim = writeCliShim({ targetRoot, homeRoot, gitRemote, findUv });
  print(`Installed Celestia Factory ${version} into ${targetRoot}.`);
  if (guard) print(guard);
  print(shim);
  if (preset !== undefined) {
    const files = [writeQuality && "quality.toml", writeFactory && "factory.toml"].filter(Boolean);
    print(`Stack preset ${preset}: wrote ${files.join(" and ")}.`);
  } else if (stack !== undefined) {
    print(`quality.toml and factory.toml exist, so --stack ${stack} was not used.`);
  }
  if (writeFactory) print(layout.note);
  if (local.recorded && local.files.length > 0) {
    print(`--force replaced ${local.files.length} Factory files you changed: ${local.files.join(", ")}.`);
  }
  if (kept.length > 0) print(`Kept ${kept.length} config files you already have.`);
  const reviewNote = codeOwnersNote(targetRoot);
  if (reviewNote !== null) print(reviewNote);
  if (firstInstall) print(ITERM_ADVICE);
  return EXIT_OK;
}

// The same rule as MainBranch in the runtime: `/` parts that start with a letter, digit or `_`.
const BRANCH_NAME = /^[A-Za-z0-9_][A-Za-z0-9_.-]*(?:\/[A-Za-z0-9_][A-Za-z0-9_.-]*)*$/;
// A name that equals, holds or sits under a Factory branch cannot exist next to it as a git ref, and macOS
// folds case in ref paths, so the compare folds case too.
const FACTORY_BRANCHES = ["staging", "factory/state", "head"];
const FACTORY_FOLDERS = ["story", "setup", "plan", "retro", "blueprint", "proposal", "wiki"];

// GitHub reads the first of these files that exists.
const CODEOWNERS_FILES = [".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"];

/** One line when CODEOWNERS gives every file to somebody, so GitHub asks them to review each PR; else null. */
export function codeOwnersNote(targetRoot) {
  const file = CODEOWNERS_FILES.find((name) => fs.existsSync(path.join(targetRoot, name)));
  if (file === undefined) return null;
  const forAll = fs
    .readFileSync(path.join(targetRoot, file), "utf8")
    .split("\n")
    .map((line) => line.replace(/(^|\s)#.*$/, "").trim().split(/\s+/))
    .filter(([pattern]) => ["*", "**", "/**"].includes(pattern))
    .at(-1);
  // The last matching line wins, and a pattern with no owner asks nobody.
  if (forAll === undefined || forAll.length < 2) return null;
  return (
    `${file} gives every file to ${forAll.slice(1).join(" ")}, so GitHub asks for that review on every PR of the Factory. ` +
    "Remove that line to stop it, or name only the folders that need it."
  );
}

/** Why name cannot be the main branch, or null when it can; MainBranch in the runtime refuses the same names. */
export function mainBranchProblem(name) {
  if (
    !BRANCH_NAME.test(name) ||
    name.includes("..") ||
    name.endsWith(".") ||
    name.endsWith(".lock") ||
    name.includes(".lock/")
  ) {
    return `"${name}" is not a branch name; use letters, digits, _, ., - and / parts`;
  }
  if (isFactoryBranch(name.toLowerCase())) {
    return `"${name}" is a Factory branch; name the product branch the User merges releases into`;
  }
  return null;
}

function isFactoryBranch(folded) {
  return (
    FACTORY_BRANCHES.some(
      (branch) => folded === branch || folded.startsWith(`${branch}/`) || branch.startsWith(`${folded}/`),
    ) || FACTORY_FOLDERS.some((folder) => folded === folder || folded.startsWith(`${folder}/`))
  );
}

/** The `main_branch` a factory.toml sets, as a basic or a literal TOML string, or null when it sets none. */
function readMainBranch(factoryToml) {
  const match = /^[ \t]*main_branch[ \t]*=[ \t]*(?:"([^"]*)"|'([^']*)')/m.exec(factoryToml);
  return match === null ? null : (match[1] ?? match[2]);
}

/**
 * The [layout] folders a new factory.toml gets from the product's _bmad/config.toml, with `{project-root}/`
 * removed: planning_artifacts and implementation_artifacts of [modules.bmm], and specs as `<output_folder>/specs`
 * of [core]. A key the BMAD config does not hold as a usable `{project-root}/` path keeps the template's default,
 * and `note` names it and why. `outputFolder` is null when the BMAD config names no usable one.
 */
export function seedLayout(targetRoot, template) {
  const defaults = (keys) => keys.map((key) => `${key} = ${readTomlString(template, "layout", key)}`).join(", ");
  const bmadPath = path.join(targetRoot, BMAD_CONFIG);
  if (!fs.existsSync(bmadPath)) {
    return {
      folders: {},
      outputFolder: null,
      note: `Layout: no ${BMAD_CONFIG}, so factory.toml keeps the defaults ${defaults(LAYOUT_FOLDERS)}.`,
    };
  }
  const bmad = fs.readFileSync(bmadPath, "utf8");
  const output = projectPath(readTomlString(bmad, "core", "output_folder"));
  const read = {
    planning_artifacts: projectPath(readTomlString(bmad, "modules.bmm", "planning_artifacts")),
    implementation_artifacts: projectPath(readTomlString(bmad, "modules.bmm", "implementation_artifacts")),
    specs: output.value === null ? { value: null, why: `output_folder: ${output.why}` } : { value: `${output.value}/specs` },
  };
  const folders = Object.fromEntries(
    Object.entries(read).filter(([, entry]) => entry.value !== null).map(([key, entry]) => [key, entry.value]),
  );
  const kept = LAYOUT_FOLDERS.filter((key) => !(key in folders));
  const note =
    kept.length === 0
      ? `Layout: ${LAYOUT_FOLDERS.join(", ")} come from ${BMAD_CONFIG}.`
      : `Layout: ${BMAD_CONFIG} gave no usable value for ${kept.map((key) => `${key} (${read[key].why})`).join(", ")}, ` +
        `so factory.toml keeps the defaults ${defaults(kept)}.`;
  return { folders, outputFolder: output.value, note };
}

/** `factoryToml` with each [layout] folder in `folders` written over the template's line. */
function withLayoutFolders(factoryToml, folders) {
  let text = factoryToml;
  for (const [key, value] of Object.entries(folders)) {
    text = text.replace(new RegExp(`^${key} = .*$`, "m"), `${key} = ${JSON.stringify(value)}`);
  }
  return text;
}

// The same refusals as ProductLayout in the runtime: folders the Factory, git, Claude Code and BMAD own.
const RESERVED_ROOTS = [".git", ".factory-runtime", ".claude", "_bmad"];

/** `{value}`: a `{project-root}/` path without the prefix; `{value: null, why}` for a value the layout refuses. */
function projectPath(value) {
  if (value === null) return { value: null, why: "not set" };
  if (!value.startsWith(PROJECT_ROOT_PREFIX)) return { value: null, why: "not a {project-root}/ path" };
  const parts = value.slice(PROJECT_ROOT_PREFIX.length).split("/").filter((part) => part !== "" && part !== ".");
  if (parts.length === 0) return { value: null, why: "the repo root" };
  if (parts.includes("..")) return { value: null, why: "holds a .. part" };
  if (RESERVED_ROOTS.includes(parts[0].toLowerCase())) return { value: null, why: `inside ${parts[0]}/` };
  if (parts.some((part) => /[*?[]/.test(part))) return { value: null, why: "holds a wildcard" };
  return { value: parts.join("/") };
}

/** The folder jscpd skips: the BMAD output folder, else the folder that holds the planning folder, or the
 * planning folder itself when it sits at the repo root. */
function jscpdFolder(outputFolder, planning) {
  if (outputFolder !== null) return outputFolder;
  const parent = path.posix.dirname(planning);
  return parent === "." ? planning : parent;
}

/** The string value of `key` in the TOML `table`, basic or literal, or null when the table does not set it. */
export function readTomlString(text, table, key) {
  let current = "";
  for (const line of text.split("\n")) {
    const header = /^\s*\[([^\[\]]+)\]\s*(?:#.*)?$/.exec(line);
    if (header !== null) {
      current = header[1].trim();
      continue;
    }
    if (current !== table) continue;
    const match = new RegExp(`^\\s*${key}\\s*=\\s*(?:"([^"]*)"|'([^']*)')`).exec(line);
    if (match !== null) return match[1] ?? match[2];
  }
  return null;
}

/** The sha256 of each file this release writes, by its path in the product; config files are the User's. */
function releaseHashes(packageRoot, branch) {
  const hashes = new Map();
  for (const [source, destination] of TREES) {
    for (const file of filesUnder(path.join(packageRoot, source), isPackaged)) {
      const relative = path.join(destination, file);
      if (isConfigPath(relative)) continue;
      const content = fs.readFileSync(path.join(packageRoot, source, file));
      const written =
        relative === QUALITY_WORKFLOW ? content.toString("utf8").replace(MAIN_BRANCH_PLACEHOLDER, branch) : content;
      hashes.set(relative, sha256(written));
    }
  }
  return hashes;
}

/**
 * The Factory files whose content this install would lose: neither what the installed release wrote nor what
 * this release writes. `recorded` is false when that install left no manifest, so each file that differs from
 * this release counts.
 */
function localChanges(packageRoot, targetRoot, release) {
  const shipped = readManifest(targetRoot);
  const replaced = replacedFolders(packageRoot, targetRoot).flatMap((folder) =>
    filesUnder(path.join(targetRoot, folder), (name) => !GENERATED_NAMES.has(name) && !name.endsWith(".pyc")).map((file) => path.join(folder, file)),
  );
  const candidates = new Set([...release.keys(), ...replaced]);
  candidates.delete(MANIFEST_FILE);
  const files = [...candidates].filter((file) => {
    if (isConfigPath(file)) return false;
    const current = hashOf(path.join(targetRoot, file));
    if (current === (release.get(file) ?? null)) return false;
    return shipped === null || current !== (shipped.get(file) ?? null);
  });
  return { recorded: shipped !== null, files: files.sort() };
}

function localChangesRefusal({ recorded, files }) {
  if (!recorded) {
    return [
      `CF615: This Factory was installed by a release that kept no list of its files, and ${files.length} files differ ` +
        "from this release. The installer cannot tell your own changes from the old release. Nothing was copied.",
      "Commit your work, install again with --force, then read `git diff` and put back each change you made.",
    ];
  }
  return [
    `CF615: You changed ${files.length} Factory files, and this install would delete those changes. Nothing was copied.`,
    ...files.map((file) => `  ${file}`),
    "Commit your work, install again with --force, then put back each change this release does not hold.",
  ];
}

function writeManifest(targetRoot, version, release) {
  const files = Object.fromEntries([...release].sort(([left], [right]) => (left < right ? -1 : 1)));
  fs.writeFileSync(path.join(targetRoot, MANIFEST_FILE), `${JSON.stringify({ version, files }, null, 2)}\n`);
}

/** The hashes the last install recorded, or null when it left no manifest that reads. */
function readManifest(targetRoot) {
  try {
    const { files } = JSON.parse(fs.readFileSync(path.join(targetRoot, MANIFEST_FILE), "utf8"));
    return new Map(Object.entries(files));
  } catch {
    return null;
  }
}

function filesUnder(folder, included, prefix = "") {
  return fs.readdirSync(path.join(folder, prefix), { withFileTypes: true }).flatMap((entry) => {
    if (!included(entry.name)) return [];
    const relative = path.join(prefix, entry.name);
    return entry.isDirectory() ? filesUnder(folder, included, relative) : [relative];
  });
}

/** The sha256 of a file's content, or null when nothing is there; a link or a folder never equals a hash. */
function hashOf(file) {
  const stats = fs.lstatSync(file, { throwIfNoEntry: false });
  if (stats === undefined) return null;
  return stats.isFile() ? sha256(fs.readFileSync(file)) : "not a regular file";
}

function sha256(content) {
  return createHash("sha256").update(content).digest("hex");
}

/** The product folders an install removes before it copies: .factory-runtime/ and each skill the package ships. */
function replacedFolders(packageRoot, targetRoot) {
  const skills = fs
    .readdirSync(path.join(packageRoot, "skills"), { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && !SKIPPED_NAMES.has(entry.name))
    .map((entry) => path.join(".claude", "skills", entry.name));
  return [RUNTIME_DIRECTORY, ...skills].filter((folder) => fs.existsSync(path.join(targetRoot, folder)));
}

/** Remove .factory-runtime/ except config/, and each skill folder the package ships; User files elsewhere stay. */
function removeFactoryOwned(packageRoot, targetRoot) {
  for (const folder of replacedFolders(packageRoot, targetRoot)) {
    const directory = path.join(targetRoot, folder);
    if (folder !== RUNTIME_DIRECTORY) {
      fs.rmSync(directory, { recursive: true, force: true });
      continue;
    }
    for (const name of fs.readdirSync(directory)) {
      if (name !== "config") fs.rmSync(path.join(directory, name), { recursive: true, force: true });
    }
  }
}

/** Whether the package's file or folder of this name goes into the product: tests and caches do not. */
function isPackaged(name) {
  return !SKIPPED_NAMES.has(name) && !/^test_.*\.py$/.test(name);
}

function copyTree(sourceDirectory, destinationDirectory, targetRoot, kept) {
  fs.mkdirSync(destinationDirectory, { recursive: true });
  for (const entry of fs.readdirSync(sourceDirectory, { withFileTypes: true })) {
    if (!isPackaged(entry.name)) continue;
    const source = path.join(sourceDirectory, entry.name);
    const destination = path.join(destinationDirectory, entry.name);
    if (entry.isDirectory()) {
      copyTree(source, destination, targetRoot, kept);
    } else if (isConfigPath(path.relative(targetRoot, destination)) && fs.existsSync(destination)) {
      kept.push(destination);
    } else {
      fs.copyFileSync(source, destination);
    }
  }
}

/** Whether a path in the product is under .factory-runtime/config/. */
function isConfigPath(relative) {
  return relative.startsWith(CONFIG_DIRECTORY + path.sep);
}

/**
 * Add the project guard to .claude/settings.json, keeping every key the User has and never adding it twice.
 * Returns a line to print when the file was left alone, else undefined.
 */
export function mergeGuardHook(targetRoot) {
  const file = path.join(targetRoot, CLAUDE_SETTINGS);
  const kept = `Kept ${CLAUDE_SETTINGS} as it is: it is not a JSON object, so the session guard was not added.`;
  let settings = {};
  if (fs.existsSync(file)) {
    try {
      settings = JSON.parse(fs.readFileSync(file, "utf8"));
    } catch {
      return kept;
    }
    if (settings === null || typeof settings !== "object" || Array.isArray(settings)) return kept;
  }
  const hooks = settings.hooks ?? {};
  const entries = hooks.SessionStart ?? [];
  if (typeof hooks !== "object" || Array.isArray(hooks) || !Array.isArray(entries)) return kept;
  if (entries.some(holdsGuard)) return undefined;
  const merged = { ...settings, hooks: { ...hooks, SessionStart: [...entries, GUARD_ENTRY] } };
  fs.mkdirSync(path.dirname(file), { recursive: true });
  // A temporary file and a rename: a Claude Code that reads mid-install sees the old file or the new one.
  const temporary = `${file}.tmp`;
  fs.writeFileSync(temporary, `${JSON.stringify(merged, null, 2)}\n`);
  fs.renameSync(temporary, file);
  return undefined;
}

function holdsGuard(entry) {
  const hooks = entry?.hooks;
  return Array.isArray(hooks) && hooks.some((hook) => String(hook?.command ?? "").includes("celestia-guard"));
}

const REPO_PART = "[A-Za-z0-9_.-]+";
// The same remotes as GitHubRepo.from_remote_url: HTTPS with or without userinfo, scp-like SSH, ssh://.
const REMOTE_URL = new RegExp(
  "^(?:https://(?:[^@/]+@)?github\\.com/|git@github\\.com:|ssh://git@github\\.com/)" +
    `(${REPO_PART})/(${REPO_PART}?)(?:\\.git)?/?$`,
);

/**
 * Write `~/.celestia/<owner>-<name>/bin/celestia`, so the User can type a documented command before
 * the first `celestia start`, which writes the same shim again. Return the line to print: the shim
 * path, or how to run the CLI from the repo when there is no GitHub origin or no `uv`.
 */
export function writeCliShim({ targetRoot, homeRoot, gitRemote, findUv }) {
  const app = path.join(path.resolve(targetRoot), CLI_APP);
  const uv = findUv();
  const slug = repoSlug(gitRemote());
  const runFromRepo = `run the CLI from the repo with: uv run --no-project ${shellQuote(app)} <command>`;
  if (uv === null) {
    return `celestia: uv is not on PATH (install it with brew install uv), so no command was written; ${runFromRepo}`;
  }
  if (slug === null) {
    return `celestia: the origin remote is not github.com/<owner>/<name>, so no command was written; ${runFromRepo}`;
  }
  const file = path.join(homeRoot, slug, "bin", CLI_SHIM);
  const command = [uv, "run", "--no-project", app].map(shellQuote).join(" ");
  try {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, `#!/bin/sh\nexec ${command} "$@"\n`, { mode: 0o755 });
    fs.chmodSync(file, 0o755);
  } catch (error) {
    return `celestia: no command was written (${error.message}); ${runFromRepo}`;
  }
  return `celestia: wrote ${file}.`;
}

/** `<owner>-<name>` from a github.com remote URL, as `GitHubRepo.slug` does; null for any other remote. */
export function repoSlug(url) {
  if (url === null || url === undefined) return null;
  const match = REMOTE_URL.exec(url.trim());
  if (match === null) return null;
  const owner = match[1];
  const name = match[2];
  if ([owner, name].some((part) => part === "." || part === "..")) return null;
  return `${owner}-${name}`;
}

/** `shlex.join` for one word: bare when the shell reads it the same, else single-quoted. */
function shellQuote(word) {
  if (/^[A-Za-z0-9_@%+=:,./-]+$/.test(word)) return word;
  return `'${word.replaceAll("'", `'"'"'`)}'`;
}

/** The `origin` URL of the repo at targetRoot, or null when there is no such remote. */
export function originUrl(targetRoot) {
  const result = spawnSync("git", ["-C", targetRoot, "remote", "get-url", "origin"], {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "ignore"],
  });
  if (result.error || result.status !== 0) return null;
  const url = result.stdout.trim();
  return url === "" ? null : resolveSshAlias(url, sshHostName);
}

const GITHUB_HOST = "github.com";
// The SSH names of github.com: the default port, and port 443 for networks that block port 22.
const GITHUB_SSH_HOSTS = new Set([GITHUB_HOST, "ssh.github.com"]);
// `ssh -G` reads ~/.ssh/config only, but a `Match exec` line runs a command; as SSH_CONFIG_TIMEOUT.
const SSH_CONFIG_TIMEOUT_MS = 10_000;
// The same SSH remotes as GitCliApi.remote_url: scp-like `user@host:path` or `ssh://user@host/path`, with a
// host that starts with a letter or digit, so it can never reach `ssh` as an option.
const SSH_REMOTE = /^(ssh:\/\/[^@/]+@|[^@/:]+@)([A-Za-z0-9][A-Za-z0-9_.-]*)([:/].+)$/;

/**
 * The remote with an SSH host alias of github.com written as `github.com`, as GitCliApi.remote_url does:
 * a User with two GitHub accounts names each one by a `Host` alias in `~/.ssh/config`. Any other URL is
 * returned as it is.
 */
export function resolveSshAlias(url, hostName) {
  const match = SSH_REMOTE.exec(url);
  if (match === null || match[2] === GITHUB_HOST || !GITHUB_SSH_HOSTS.has(hostName(match[2]))) return url;
  return `${match[1]}${GITHUB_HOST}${match[3]}`;
}

/** The `HostName` that `~/.ssh/config` gives host, or null; `ssh -G` prints the config and never connects. */
export function sshHostName(host, run = spawnSync) {
  const result = run("ssh", ["-G", host], {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "ignore"],
    timeout: SSH_CONFIG_TIMEOUT_MS,
  });
  if (result.error || result.status !== 0) return null;
  const line = result.stdout.split("\n").find((entry) => entry.startsWith("hostname "));
  return line === undefined ? null : line.slice("hostname ".length).trim();
}

/** The absolute path of a tool on PATH, or null: a shim cannot rely on the PATH an Agent gets. */
export function findExecutable(name, pathVariable = process.env.PATH ?? "") {
  for (const folder of pathVariable.split(path.delimiter)) {
    if (folder === "") continue;
    const candidate = path.resolve(folder, name);
    if (isExecutableFile(candidate)) return candidate;
  }
  return null;
}

function isExecutableFile(file) {
  try {
    fs.accessSync(file, fs.constants.X_OK);
    return true;
  } catch {
    return false;
  }
}

/** Run the Python tool check of Story 1.1, so the tool list and minimums live in one place. */
export function runToolCheckWithUv(packageRoot, run = spawnSync) {
  const cliApp = path.join(packageRoot, "runtime", "celestia", "apps", "cli_app.py");
  const result = run("uv", ["run", "--no-project", cliApp, "install-check", "--tools-only"], {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "inherit"],
  });
  if (result.error?.code === "ENOENT") {
    return { exitCode: EXIT_REFUSED, output: "uv: missing. Install: brew install uv" };
  }
  if (result.error || result.status === null) {
    return { exitCode: EXIT_FAILED, output: `The tool check did not run: ${result.error ?? result.signal}` };
  }
  return { exitCode: result.status, output: result.stdout.trimEnd() };
}

/** Ask for the stack preset on a terminal; with no terminal or at end of input, use "other". */
export async function askPresetOn(input, output) {
  if (!input.isTTY) return "other";
  // The line iterator keeps lines typed ahead; question() drops a line that arrives before the next call.
  const lines = readline.createInterface({ input, output });
  lines.setPrompt(`Stack preset (${STACK_PRESETS.join(", ")}) [other]: `);
  let closed = false;
  lines.once("close", () => {
    closed = true;
  });
  try {
    lines.prompt();
    for await (const line of lines) {
      const answer = line.trim();
      if (answer === "") return "other";
      if (STACK_PRESETS.includes(answer)) return answer;
      output.write(`"${answer}" is not a preset. Pick one of ${STACK_PRESETS.join(", ")}.\n`);
      if (!closed) lines.prompt();
    }
    return "other";
  } finally {
    lines.close();
  }
}
