// Uses the application on an Android phone or emulator, as a person would.
//   node mobile/test/phone.mjs <folder of the screenshots>
// Needs adb, Playwright, the debug application installed, and the site on port 5173.
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { _android as android } from "playwright";

const APP = "com.tradingfloor.simulator";
const SITE = "http://localhost:5173";
/** This computer, seen from the emulator. */
const PHONE = "http://10.0.2.2";
const PHONE_SITE = `${PHONE}:5173`;
const folder = process.argv[2] ?? "screens";
const account = { email: "phone@example.com", password: "Salle-Marche-2026" };
mkdirSync(folder, { recursive: true });

const adb = (...command) => execFileSync("adb", command, { maxBuffer: 64 * 1024 * 1024 });
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const photo = (name) => writeFileSync(`${folder}/${name}.png`, adb("exec-out", "screencap", "-p"));
const start = () => adb("shell", "am", "start", "-W", "-n", `${APP}/.MainActivity`);

function check(isTrue, message) {
  if (!isTrue) throw new Error(message);
  console.log(`ok  ${message}`);
}

/** What Android itself shows, outside the site. */
function screen() {
  adb("shell", "uiautomator", "dump", "/sdcard/ui.xml");
  const page = adb("exec-out", "cat", "/sdcard/ui.xml").toString();
  // The home screen of a slow emulator can stop. Our application must never do so.
  const [, stopped] = /text="([^"]*) isn(?:'|&apos;|’)t responding"/.exec(page) ?? [];
  if (!stopped) return page;
  if (stopped === "Trading Floor") throw new Error("The application stopped answering.");
  press(page, "Wait");
  return screen();
}

function press(page, words) {
  const [, left, top, right, bottom] = new RegExp(`text="${words}"[^>]*bounds="\\[(\\d+),(\\d+)\\]\\[(\\d+),(\\d+)\\]"`).exec(page);
  adb("shell", "input", "tap", String((+left + +right) / 2), String((+top + +bottom) / 2));
}

async function native(wanted) {
  let seen;
  for (let left = 30; left > 0; left--) {
    try {
      const page = screen();
      if (page.includes(wanted)) return true;
      seen = [...page.matchAll(/ text="([^"]+)"/g)].map(([, text]) => text).join(" | ");
    } catch (error) {
      // Android refuses while the screen moves.
      seen = String(error);
    }
    await sleep(1000);
  }
  console.log(`Expected "${wanted}". On the screen: ${seen}`);
  return false;
}

/** The field has the focus, and its old text is selected. */
async function type(address) {
  adb("shell", "input", "text", address);
  // A busy phone loses the Enter key of a keyboard that is still opening.
  if (!(await native(`text="${address}"`))) throw new Error(`The phone did not receive ${address}.`);
  tap("Open");
}

const tap = (words) => press(screen(), words);

async function post(path, body, token) {
  const answer = await fetch(`${SITE}/api/v1${path}`, {
    method: "POST", body: JSON.stringify(body),
    headers: { "content-type": "application/json", ...(token && { authorization: `Bearer ${token}` }) },
  });
  if (!answer.ok) throw new Error(`${path}: ${answer.status} ${await answer.text()}`);
  return answer.json();
}

/** Says what the phone showed when something went wrong. */
async function explain(error) {
  photo("failure");
  console.log(adb("shell", "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'").toString());
  console.log(adb("shell", "dumpsys", "webviewupdate").toString().split("\n").slice(0, 4).join("\n"));
  console.log(adb("logcat", "-d", "-s", "chromium:*", "AndroidRuntime:E").toString().slice(-4000));
  if (page) {
    const text = await page.evaluate(() => `${location.href}\n${document.body.innerText}`).catch(String);
    console.log(`Page: ${text.slice(0, 1500)}`);
  }
  console.error(error);
  process.exit(1);
}

let page;
process.on("uncaughtException", (error) => void explain(error));

const { access_token: token } = await post("/auth/register", { ...account, username: "phone", accept_terms: true });
await post("/onboarding", {
  full_name: "Phone Test", experience_level: "beginner", interests: ["stocks"], starting_capital: "100000",
}, token);

// A phone that has just started is still busy: other applications stop answering,
// and the connection moves between Wi-Fi and mobile data.
adb("shell", "settings", "put", "global", "hide_error_dialogs", "1");
for (let steady = 0, left = 60; steady < 8; left--) {
  if (left === 0) throw new Error("The phone does not reach the site.");
  try {
    adb("shell", "nc -z -w 2 10.0.2.2 5173 </dev/null");
    steady++;
  } catch {
    steady = 0;
  }
  await sleep(2000);
}

const [device] = await android.devices();
const open = async () => {
  start();
  page = await (await device.webView({ pkg: APP }, { timeout: 90_000 })).page();
  page.setDefaultTimeout(60_000);
  return page;
};


start();
check(await native("Address of the trading floor"), "asks for the address at the first start");
await type("nom.duckdns.org");
check(await native("address of the example"), "refuses the address of the example");
// The first server closes every connection. The second one is somebody else's.
const broken = createServer().on("connection", (socket) => socket.resetAndDestroy()).listen(5998);
const other = createServer((_, answer) => answer.end("<h1>Hello</h1>")).listen(5999);
await type(`${PHONE}:5998`);
check(await native("does not answer"), "explains a wrong address");
await sleep(5000);
check(await native("Change the address"), "keeps this message and proposes to change the address");
photo("0-wrong-address");
tap("Change the address");
await native("Address of the trading floor");
await type(`${PHONE}:5999`);
check(await native("This is another site"), "does not open another site");
tap("Change the address");
await native("Address of the trading floor");
broken.close();
other.close();
await type(PHONE_SITE);
page = await open();
await page.getByLabel("Email").fill(account.email);
await page.locator("input[name=password]").fill(account.password);
await sleep(1500);
photo("1-sign-in");
await page.getByRole("button", { name: "Sign in", exact: true }).click();
await page.waitForURL("**/dashboard");
check(true, "signs in");
await page.getByText("Total value").first().waitFor();
await sleep(3000);
photo("2-overview");

const bar = page.getByRole("navigation", { name: "Shortcuts" });
await bar.getByRole("link", { name: "Trading" }).click();
await page.waitForURL("**/trade**");
await sleep(4000);
photo("3-trading");
await bar.getByRole("button", { name: "Menu" }).click();
await sleep(1000);
photo("4-menu");
await page.getByRole("link", { name: "Learn", exact: true }).click();
await page.waitForURL("**/learn");
check(true, "opens the pages from the bar and the menu");
await sleep(3000);
photo("5-learn");

screen();
adb("shell", "input", "keyevent", "BACK");
await page.waitForURL("**/trade**");
check(true, "the back button returns to the previous page");

adb("shell", "input", "keyevent", "HOME");
await sleep(2000);
adb("shell", "am", "force-stop", APP);
await sleep(1000);
page = await open();
await page.waitForURL("**/dashboard");
check(true, "keeps the session after a complete stop");

adb("shell", "am", "force-stop", APP);
adb("shell", "svc", "wifi", "disable");
adb("shell", "svc", "data", "disable");
await sleep(3000);
start();
check(await native("does not answer"), "explains a lost connection");
photo("6-no-connection");
adb("shell", "svc", "wifi", "enable");
adb("shell", "svc", "data", "enable");

adb("shell", "pm", "clear", APP);
await device.close();
console.log("The application works on this phone.");
