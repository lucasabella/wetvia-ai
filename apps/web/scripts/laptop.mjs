import { build } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import {
  readFileSync,
  readdirSync,
  writeFileSync,
  appendFileSync,
} from "node:fs";
import { join } from "node:path";
const [dir, file] = process.argv.slice(2);
const bundle = await build({
  configFile: false,
  plugins: [svelte({ configFile: false })],
  define: { "process.env.NODE_ENV": JSON.stringify("production") },
  build: {
    write: false,
    target: "es2022",
    cssCodeSplit: false,
    lib: {
      entry: "src/lib/features/desk/standalone.ts",
      name: "WetviaApp",
      formats: ["iife"],
    },
  },
});
const output = [bundle].flat().flatMap((b) => b.output);
const js = output.find((o) => o.type === "chunk").code;
const css = output.find((o) => o.fileName.endsWith(".css")).source;
const fonts = [
  ["inter", "Inter Variable"],
  ["source-serif-4", "Source Serif 4 Variable"],
]
  .map(([id, font]) => {
    const folder = "node_modules/@fontsource-variable/" + id;
    const data = readFileSync(
      folder + "/files/" + id + "-latin-wght-normal.woff2",
      "base64",
    );
    const license = readFileSync(folder + "/LICENSE", "utf8");
    return (
      "/* " +
      license.replaceAll("*/", "") +
      " */@font-face{font-family:'" +
      font +
      "';font-weight:200 900;src:url(data:font/woff2;base64," +
      data +
      ") format('woff2')}"
    );
  })
  .join("");
writeFileSync(
  file,
  `<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; connect-src https://gegevensmagazijn.tweedekamer.nl; base-uri 'none'; form-action 'none'"><title>Wetvia · Nederlandse wetgeving</title><style>body{margin:0}${fonts}${css}</style><body><noscript>Schakel JavaScript in om Wetvia te openen.</noscript><div id="app"></div>`,
);
for (const name of readdirSync(dir).sort()) {
  if (!/^[a-zA-Z0-9_-]+\.gz$/.test(name)) continue;
  appendFileSync(
    file,
    '<script type="application/octet-stream" id="data-' +
      name.slice(0, -3) +
      '">' +
      readFileSync(join(dir, name), "base64") +
      "</script>",
  );
}
appendFileSync(
  file,
  "<script>" +
    js.replace(/<\/script/gi, "<\\/script") +
    "</script></body></html>",
);
