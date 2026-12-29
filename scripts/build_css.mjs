import { readFile, writeFile, readdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { compile } from "tailwindcss";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const inputPath = path.join(root, "static/css/input.css");
const outputPath = path.join(root, "static/css/app.css");

async function walk(directory) {
  const entries = await readdir(directory, { withFileTypes: true });
  const files = [];
  for (const entry of entries) {
    const fullPath = path.join(directory, entry.name);
    if (entry.isDirectory()) files.push(...await walk(fullPath));
    else if (entry.isFile() && entry.name.endsWith(".html")) files.push(fullPath);
  }
  return files;
}

function collectCandidates(source) {
  const candidates = new Set();
  const pattern = /\bclass_?\s*=\s*["']([^"']+)["']/g;
  for (const match of source.matchAll(pattern)) {
    for (const token of match[1].split(/\s+/)) {
      if (token && !token.includes("{{") && !token.includes("}}")) candidates.add(token);
    }
  }
  return [...candidates];
}

const sources = await Promise.all((await walk(path.join(root, "templates"))).map((file) => readFile(file, "utf8")));
const candidates = collectCandidates(sources.join("\n"));
const legacySafelist = await readFile(path.join(root, "static/css/safelist.txt"), "utf8").catch(() => "");
for (const token of legacySafelist.split(/\s+/)) {
  if (token && !token.includes("{{") && !token.includes("}}")) candidates.push(token);
}
const input = await readFile(inputPath, "utf8");
const tailwindRoot = path.dirname(path.dirname(fileURLToPath(import.meta.resolve("tailwindcss"))));

const compiler = await compile(input, {
  base: root,
  loadStylesheet: async (id) => {
    const known = {
      tailwindcss: path.join(tailwindRoot, "index.css"),
      "tailwindcss/theme": path.join(tailwindRoot, "theme.css"),
      "tailwindcss/preflight": path.join(tailwindRoot, "preflight.css"),
      "tailwindcss/utilities": path.join(tailwindRoot, "utilities.css"),
    };
    const resolved = known[id] || id;
    return { content: await readFile(resolved, "utf8"), base: tailwindRoot };
  },
});

const css = compiler.build(candidates);
await writeFile(outputPath, `${css}\n`, "utf8");
console.log(`Built ${outputPath} with ${candidates.length} utility candidates.`);
