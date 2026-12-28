// Gộp CSS + font vào từng file HTML để trình xem trước hiển thị được (không cần tải file ngoài).
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..", "..");
const fontRoot = join(root, "frontend", "node_modules", "@fontsource");

const fontLinks = [
  ["inter", 400], ["inter", 500], ["inter", 600], ["inter", 700], ["inter", 800],
  ["jetbrains-mono", 400], ["jetbrains-mono", 500],
];

function inlineFont(family, weight) {
  let css = "";
  for (const subset of ["latin", "vietnamese"]) {
    const file = join(fontRoot, family, `${subset}-${weight}.css`);
    let text;
    try {
      text = readFileSync(file, "utf8").replace(/\r\n/g, "\n");
    } catch {
      continue;
    }
    text = text.replace(/url\(\.\/files\/([^)]+)\)/g, (_m, name) => {
      const b64 = readFileSync(join(fontRoot, family, "files", name)).toString("base64");
      return `url(data:font/woff2;base64,${b64})`;
    });
    css += text + "\n";
  }
  return css;
}

const baseCss = readFileSync(join(here, "demo.css"), "utf8");
const fontsCss = fontLinks.map(([f, w]) => inlineFont(f, w)).join("\n");
const allCss = fontsCss + "\n" + baseCss;

const pages = [
  ["01_components.html", "demo1.html"],
  ["02_layout.html", "demo2.html"],
  ["03_home.html", "demo3.html"],
  ["04_pages.html", "demo4.html"],
  ["05_detail.html", "demo5.html"],
];

for (const [src, out] of pages) {
  let html = readFileSync(join(here, src), "utf8");
  html = html.replace(/<link rel="stylesheet" href="(?:\.\.\/\.\.\/frontend\/node_modules\/@fontsource\/[^"]+|demo\.css)">\s*/g, "");
  html = html.replace("</head>", `<style>\n${allCss}\n</style>\n</head>`);
  writeFileSync(join(here, out), html);
  console.log("built", out, (html.length / 1024).toFixed(0) + " KB");
}
