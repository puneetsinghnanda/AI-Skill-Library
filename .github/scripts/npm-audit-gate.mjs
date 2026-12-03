// node-audit gate: fails on high or critical advisories in production dependencies, except those
// listed in .github/npm-audit-allow.json before their review_by date. An exception applies only to
// its advisory IDs in its package. Usage: node npm-audit-gate.mjs <allow.json>
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

const allowFile = process.argv[2];
const allow = JSON.parse(readFileSync(allowFile, "utf8")).allow ?? [];
const today = new Date().toISOString().slice(0, 10);
const allowed = new Map(); // GHSA id -> entry
let failed = false;
for (const e of allow) {
  const validIds = Array.isArray(e.ids) && e.ids.length > 0 && e.ids.every((i) => typeof i === "string" && /^GHSA-/.test(i));
  if (!validIds || !e.package || !e.reason || !/^\d{4}-\d{2}-\d{2}$/.test(e.review_by ?? "")) {
    console.error(`::error::${allowFile}: every entry needs ids (a non-empty array of GHSA IDs), a package, a reason and a review_by date (YYYY-MM-DD)`);
    failed = true;
  } else if (e.review_by < today) {
    console.error(`::error::${allowFile}: the exception for ${e.package} expired on ${e.review_by}; renew or remove it`);
    failed = true;
  } else {
    for (const id of e.ids) allowed.set(id, e);
  }
}

let out, stderr;
try {
  out = execFileSync("npm", ["audit", "--omit=dev", "--json"], {
    encoding: "utf8",
    maxBuffer: 64 * 1024 * 1024,
    shell: process.platform === "win32",
  });
} catch (err) {
  out = err.stdout; // npm audit exits 1 when it finds anything
  stderr = err.stderr ?? err.message;
}
let report;
try {
  report = JSON.parse(out);
} catch {
  console.error("::error::npm audit output could not be parsed");
  if (stderr) console.error(String(stderr));
  process.exit(1);
}
if (report.error) {
  console.error(`::error::npm audit failed: ${report.error.summary ?? JSON.stringify(report.error)}`);
  process.exit(1);
}
if (typeof report.vulnerabilities !== "object" || report.vulnerabilities === null) {
  console.error(`::error::npm audit report has no 'vulnerabilities' object (auditReportVersion ${report.auditReportVersion})`);
  process.exit(1);
}
const seen = new Set();
for (const [name, v] of Object.entries(report.vulnerabilities)) {
  for (const via of v.via ?? []) {
    if (typeof via !== "object" || !["high", "critical"].includes(via.severity)) continue;
    const id = (via.url ?? "").split("/").pop();
    const key = `${id} ${via.name}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const e = allowed.get(id);
    if (e && e.package === via.name) {
      console.log(`allowed until ${e.review_by}: ${id} (${via.severity}) in ${via.name}: ${via.title}`);
    } else {
      console.error(`::error::${id} (${via.severity}) in ${name}: ${via.title} ${via.url}`);
      failed = true;
    }
  }
}
process.exit(failed ? 1 : 0);
