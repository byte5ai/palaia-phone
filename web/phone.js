// Bundled with a trusted dashboard. No add-on markup or scripts cross the relay.
const template = `<style>
*{box-sizing:border-box}
:host{display:block;container-type:inline-size;margin:0;color:var(--foreground,#1d232c);background:var(--background,#fff);font:14px/1.45 var(--font-sans,system-ui,sans-serif)}
button{font:inherit;cursor:pointer;color:inherit}button{border:0;background:none;font-weight:600;display:inline-flex;justify-content:center;align-items:center;gap:8px}button:hover{background:var(--accent,#e6f0f6);color:var(--accent-foreground,#172033)}
button:focus-visible,summary:focus-visible{outline:3px solid var(--ring,#009fe3);outline-offset:3px}
svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.85;stroke-linecap:round;stroke-linejoin:round;flex:none}
.group,header,.top,.track,.wave-row,.caption,.actions,footer,.metric{display:flex;align-items:center;gap:10px}
#app{--bg:#f4f6fa;--surface:#fff;--line:#e2e6ee;--fg:#1d232c;--secondary:#4b5563;--action:#0369a1;--hover:#04618f;--on:#fff;--tint:#e6f0f6;--ok:#157a3a;--okbg:#e8f2eb;--red:#b91c1c;--redbg:#f8e8e8;--a:#1467b0;--b:#7050ba;--fade:rgba(96,150,255,.13);--purple:rgba(160,110,255,.12);padding:clamp(16px,4vw,32px);border:1px solid var(--line);border-radius:var(--radius,12px);background:radial-gradient(ellipse at 87% 35%,var(--fade),transparent 65%),radial-gradient(ellipse at 96% 78%,var(--purple),transparent 52%),var(--bg);color:var(--fg);font-family:Inter,system-ui,sans-serif}
@media(prefers-color-scheme:dark){#app{--bg:#060a12;--surface:#0d1320;--line:#222a3a;--fg:#eef2f8;--secondary:#bec9dc;--action:#88eaff;--hover:#cbf8ff;--on:#060a12;--tint:#10283c;--ok:#4ade80;--okbg:#0f2c26;--red:#f87171;--redbg:#2e1722;--a:#74c6ff;--b:#c3aaff;--fade:rgba(18,36,85,.53);--purple:rgba(54,22,90,.33)}}
main{max-width:740px;margin:auto}header{justify-content:space-between;flex-wrap:wrap}
.logo{display:grid;place-items:center;width:40px;height:40px;border-radius:10px;background:linear-gradient(135deg,#4f6bea,#047ca5 65%,#7458cc);color:white}
.logo svg{width:23px;height:23px}
h1,h2,p{margin:0}h1{font-size:23px;letter-spacing:-.7px;font-weight:650}h2{font-size:clamp(20px,3.8vw,25px);line-height:1.25;letter-spacing:-.65px;font-weight:620;text-wrap:balance}
.badge{color:var(--action);background:var(--tint);padding:3px 9px;border-radius:999px;font-size:12px;font-weight:600}
.caption{color:var(--secondary);font-size:13px;gap:6px}.caption svg,footer svg{width:17px;height:17px}
.track{list-style:none;padding:0;margin:26px 0 20px;gap:0;justify-content:space-between}
.track li{display:flex;align-items:center;gap:7px;line-height:1.25;font-size:13px;color:var(--secondary);font-weight:550}
.track li:not(:last-child){flex:1}
.track li:not(:last-child):after{content:"";flex:1;height:1px;background:var(--line);margin:0 clamp(6px,1.8vw,16px) 0 4px}
.track i{border-radius:50%;width:24px;height:24px;border:1px solid var(--line);display:grid;place-items:center;font-style:normal;font-weight:650;background:var(--surface);font-size:12px}
.track .complete i{color:var(--ok);background:var(--okbg);border-color:transparent}.track .current{color:var(--action);font-weight:650}.track .current i{color:var(--on);background:var(--action);border-color:transparent}
.track svg{width:15px;height:15px;stroke-width:2.5}
section{padding:clamp(16px,3.6vw,28px);background:var(--surface);border:1px solid var(--line);border-radius:10px;box-shadow:0 1px 2px rgb(15 21 32 / .05)}
.top{justify-content:space-between}.desc{color:var(--secondary);margin-top:8px;font-size:14px;max-width:62ch}
#timer{font-variant-numeric:tabular-nums;font-weight:650;font-size:22px;color:var(--action);white-space:nowrap}
.meters{margin:20px 0 18px;border-block:1px solid var(--line)}
.wave-row{gap:14px;padding:13px 0;color:var(--a)}
.wave-row+.wave-row{border-top:1px solid var(--line);color:var(--b)}
.route{width:150px;flex-shrink:0;display:grid;gap:2px}.route b{font-size:14px;color:var(--fg);font-weight:600}.route small{font-size:12px;color:var(--secondary)}
.wave{flex:1;height:42px;width:100%;min-width:0;stroke-width:2.6px}
.state{display:flex;align-items:center;gap:6px;justify-content:flex-end;font-size:13px;font-weight:600;min-width:86px;color:var(--secondary)}
.state svg{width:16px;height:16px}.ok{color:var(--ok)}.bad{color:var(--red)}
.actions{justify-content:space-between;flex-wrap:wrap;gap:8px}
.actions button{font-size:14px;min-height:44px;padding:10px 15px;border-radius:8px}
.actions button:disabled{opacity:.6;cursor:default}
.primary{color:var(--on);background:var(--action)}.primary:hover{color:var(--on);background:var(--hover)}.actions .danger{background:#b91c1c;color:white}.actions .danger:hover{background:#991818}
.actions .plain{background:transparent;color:var(--action);padding-inline:6px}.actions .plain:hover{background:var(--tint);color:var(--action)}
.actions svg{width:17px;height:17px}
#progress{height:5px;border-radius:3px;background:var(--line);margin-top:16px;overflow:hidden}#progress div{background:var(--action);height:100%;transition:width .1s linear}
details{border-top:1px solid var(--line);margin-top:18px;padding-top:12px;font-size:13px;color:var(--secondary)}
summary{cursor:pointer;width:fit-content}summary:hover{color:var(--action)}.metric{justify-content:space-between;flex-wrap:wrap;margin-top:8px}.metric b{font-weight:550;color:var(--fg)}
footer{margin-top:16px;font-size:12px;color:var(--secondary);line-height:1.55;align-items:flex-start}
[hidden]{display:none!important}
@container (max-width:550px){.track li{flex-direction:column;flex:1;text-align:center;gap:6px;font-size:12px}.track li:after{display:none}.track{margin:20px 0 16px}.wave-row{display:grid;grid-template-columns:20px 1fr auto;gap:6px 10px}.wave-row .wave{grid-area:2/1/3/4;height:32px}.route{width:auto}.state{min-width:0}.actions button{width:100%}.actions{flex-direction:column-reverse}.top{align-items:flex-start;flex-wrap:wrap}.caption{font-size:12px}}
@media(prefers-reduced-motion:reduce){#progress div{transition:none}}
#browser{height:clamp(340px,65vh,720px);overflow:hidden;background:#101624;border-radius:8px;margin-top:12px}
#chat{margin-top:16px}
#chat button{min-height:44px;color:var(--action);padding:0 12px}
#chromium{margin-top:12px;color:var(--action)}
#notice{color:var(--secondary)}
</style>
<svg style="position:absolute;width:0;height:0" aria-hidden="true"><defs>
<symbol id="phone" viewBox="0 0 24 24"><path d="M5 3h3l2 5-2.5 2a15 15 0 0 0 6.5 6.5l2-2.5 5 2v3a2 2 0 0 1-2 2A18 18 0 0 1 3 5a2 2 0 0 1 2-2Z"/></symbol>
<symbol id="mic" viewBox="0 0 24 24"><rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10v2a7 7 0 1 0 14 0v-2m-7 9v3m-4 0h8"/></symbol>
<symbol id="sound" viewBox="0 0 24 24"><path d="M3 9h4l5-4v14l-5-4H3zm13 0q3 3 0 6m3-9q6 6 0 12"/></symbol>
<symbol id="yes" viewBox="0 0 24 24"><path d="m5 12 4 4 10-10"/></symbol>
<symbol id="lock" viewBox="0 0 24 24"><rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/></symbol>
<symbol id="back" viewBox="0 0 24 24"><path d="M3 4v6h6M3 10a9 9 0 1 1 2 9"/></symbol>
<symbol id="next" viewBox="0 0 24 24"><path d="M4 12h16m-7-7 7 7-7 7"/></symbol>
<symbol id="stop" viewBox="0 0 24 24"><rect x="5" y="5" width="14" height="14" rx="2" fill="currentColor"/></symbol>
<symbol id="warn" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 8v5m0 3v.1"/></symbol>
</defs></svg>
<div id="app"><main>
<header><div class="group"><div class="logo"><svg><use href="#phone"/></svg></div><h1>Telefon</h1><span class="badge">Beta</span></div>
<div class="caption"><svg><use href="#lock"/></svg>Nur lokale Testanrufe</div></header>
<ol class="track" id="track" aria-label="Fortschritt"></ol>
<section>
<p id="notice" role="status">Telefon wird verbunden …</p>
<button id="retry" hidden>Erneut verbinden</button>
<div id="controls" hidden>
<div class="top"><h2 aria-live="polite" id="title"></h2><span id="timer"></span></div>
<p class="desc" id="intro"></p>
<div id="progress" hidden><div id="fill"></div></div>
<div class="meters" id="meters"></div>
<div class="actions"><button id="alt" class="plain"></button><button id="go" class="primary"></button></div>
<details id="details"><summary>Technische Details</summary><div id="data"></div><button id="chromium" hidden>Chromium ausprobieren</button></details>
</div>
<div id="chat" hidden>
  <div class="top"><b>ChatGPT</b><button id="hide">Browser ausblenden</button></div>
  <p class="desc">Die Sitzung läuft beim Ausblenden weiter. Wenn du das Add-on stoppst, wird das Browserprofil gelöscht.</p>
  <p id="chatState" role="status"></p><div id="browser" role="application" aria-label="ChatGPT im isolierten Browser"></div>
</div>
</section>
<footer><svg><use href="#lock"/></svg><span>Das Add-on speichert keine Gesprächsinhalte. Der Testsatz erreicht die aktive Voice-Sitzung bei ChatGPT. Über das Dashboard hörst du kein Gespräch.</span></footer></main></div>`;

const pages = {
  first: [0, "Zuerst die Audiowege prüfen", "Wir senden zwei Testtöne und prüfen die lokale Telefonverbindung. Dafür brauchst du keine Anmeldung.", "Audiotest starten", "check", false],
  checking: [0, "Audiotest läuft", "Wir prüfen beide Richtungen und bauen zwei lokale Verbindungen auf.", "", "", false],
  sip: [0, "Audiowege geprüft", "Die Testtöne kamen getrennt an. Wir prüfen jetzt zwei lokale Telefonverbindungen.", "", "", false],
  muted_device: [0, "Audiogerät stummgeschaltet", "Hebe die Stummschaltung auf. Falls das Gerät stumm bleibt, starte das Add-on neu und wiederhole den Audiotest.", "Audiotest starten", "check", true],
  failed: [0, "Audiotest fehlgeschlagen", "Schließe alle Browserfenster und prüfe, ob die Audiogeräte aktiv sind. Versuche den Test dann erneut.", "Audiotest starten", "check", true],
  sip_failed: [0, "Telefonverbindung fehlgeschlagen", "Die Audiowege funktionieren. Wiederhole die Prüfung der lokalen Verbindung.", "Audiotest starten", "check", true],
  login: [1, "Beide Audiowege funktionieren", "Öffne ChatGPT und melde dich dort an. Wähle die Unterhaltung mit deinem Dot.", "ChatGPT öffnen", "firefox", false],
  browser_failed: [1, "Der Browser wurde beendet", "Öffne ChatGPT erneut mit Firefox. Falls das fehlschlägt, starte das Add-on neu.", "ChatGPT öffnen", "firefox", true],
  voice: [2, "Starte Voice mit deinem Dot", "Öffne deinen Dot in ChatGPT, starte Voice und erlaube den Mikrofonzugriff. Wenn beide Audiowege aktiv sind, kannst du den Browser ausblenden.", "Zum Chat", "chat", false],
  mute: [2, "Audio stumm oder pausiert", "Prüfe Mikrofon und Wiedergabe in ChatGPT und setze Voice fort. Wir prüfen die Verbindung automatisch.", "Zum Chat", "chat", true],
  extra: [2, "Weitere Audiostreams erkannt", "Schließe andere Tabs und lass nur einen Sprachchat geöffnet.", "Zum Chat", "chat", true],
  devices: [2, "Audiogeräte nicht verfügbar", "Warte einen Moment. Bleibt die Verbindung unterbrochen, starte das Add-on neu.", "Zum Chat", "chat", true],
  ready: [3, "Bereit für den Testanruf", "Wir sprechen einen kurzen englischen Satz und messen zehn Sekunden lang, ob dein Dot antwortet.", "Testanruf starten", "call", false],
  starting: [3, "Testanruf wird aufgebaut", "Wir verbinden das lokale Telefon mit der aktiven Voice-Sitzung.", "Anruf stoppen", "stop", false],
  live: [3, "Lokaler Testanruf läuft", "Wir sprechen einen kurzen Satz und prüfen, ob ein Signal vom Dot zurückkommt.", "Anruf stoppen", "stop", false],
  stopping: [3, "Anruf wird beendet", "Wir trennen die lokale Telefonverbindung.", "", "", false],
  stopped: [3, "Test abgebrochen", "Du hast den Anruf beendet. Die Messung wurde verworfen.", "Erneut starten", "call", false],
  done: [3, "Signal empfangen", "Der Testsatz ging an den Sprachchat. Vom Browser kam ein Signal zurück. Ob dein Dot den Satz verstanden hat, lässt sich so nicht prüfen.", "Noch einmal testen", "call", false],
  silent: [3, "Kein Antwortsignal", "Die Verbindung war stabil, aber es war still. Bitte deinen Dot per Text um eine Antwort während des nächsten Tests.", "Erneut starten", "call", true],
  brief: [3, "Antwortsignal zu kurz", "Weniger als 100 Millisekunden Signal reichen für den Test nicht aus. Bitte deinen Dot, während des Tests zu sprechen.", "Erneut starten", "call", true],
  drop: [3, "Rückkanal unterbrochen", "Wir haben den Test beendet. Prüfe, ob Voice noch verbunden ist.", "Verbindung prüfen", "retry", true],
  loss: [3, "Zu wenige Audiopakete", "Das Ergebnis ist unvollständig. Prüfe die Verbindung und starte den Test erneut.", "Erneut starten", "call", true],
  connection: [3, "Testanruf fehlgeschlagen", "Die lokale Verbindung ist fehlgeschlagen. Prüfe Voice und versuche es erneut.", "Erneut starten", "call", true],
};
pages.in = pages.out = pages.checking;

// The scene "extra" for a single tab on a device that is not the phone's.
const wrongDevice = [2, "ChatGPT nutzt das falsche Audiogerät", "Starte ChatGPT neu und danach Voice. Du bleibst angemeldet.", "ChatGPT neu starten", "firefox", true];

const labels = {
  checked: "Geprüft", waiting: "Wartet", tone: "Testton", active: "Aktiv",
  inactive: "Inaktiv", check: "Prüfen", ended: "Beendet", sent: "Gesendet",
  signal: "Signal", drop: "Ausfall", loss: "Lücken", brief: "Zu kurz",
  silent: "Stille", received: "Empfangen",
};

const count = n => Number.isSafeInteger(n) && n >= 0;
const level = row => Array.isArray(row) && row.length === 100 &&
  row.every(n => count(n) && n <= 127);

function valid(state) {
  return state?.v === 1 && count(state.revision) && typeof state.scene === "string" &&
    Object.hasOwn(pages, state.scene) && typeof state.browser === "boolean" &&
    Array.isArray(state.actions) && state.actions.length <= 3 &&
    state.actions.every(a => ["check","firefox","chromium","call","retry","stop"].includes(a)) &&
    Array.isArray(state.routes) && state.routes.length === 2 &&
    state.routes.every(r => typeof r === "string" && Object.hasOwn(labels, r)) &&
    Array.isArray(state.levels) && state.levels.length === 2 && state.levels.every(level) &&
    [undefined, null, "tab", "device"].includes(state.cause) && count(state.remainingMs) && state.remainingMs <= 10000 &&
    count(state.packets) && count(state.active) && state.active <= state.packets;
}

function icon(id) {
  return `<svg aria-hidden="true"><use href="#${id}"/></svg>`;
}

/**
 * mount(host, open, RFB) returns a cleanup function for route unmount.
 * open() creates a fresh, ticketed WebSocket to the installed add-on screen.
 * RFB is the dashboard's bundled noVNC client, only instantiated on demand.
 */
export function mount(host, open, RFB) {
  const box = document.createElement("div");
  box.lang = "de";
  const root = box.attachShadow({mode: "open"});
  root.innerHTML = template;
  host.append(box);
  const el = id => root.getElementById(id);
  let current, control, screen, viewer, timer;
  let disposed = false, opening = false, showOnStart = false;
  let browserAttempt = 0;

  el("meters").innerHTML = ["Telefon → Dot","Dot → Telefon"].map((name,i) =>
    `<div class="wave-row">${icon(i ? "sound":"mic")}<div class="route"><b>${name}</b>
      <small>${i ? "Antwortsignal":"Testsatz"}</small></div>
      <svg aria-hidden="true" class="wave" viewBox="0 0 400 44" preserveAspectRatio="none">
      <path id="wave${i}"/></svg><span class="state" id="status${i}"></span></div>`).join("");
  el("data").innerHTML = [
    ["Audio","48 kHz · Mono"],["Telefonie","Lokaler SIP-Test · G.711"],
    ["Testdauer","10 Sekunden"],["Mindestempfang","450 von 500 Paketen"],
    ["Mindestsignal","100 Millisekunden"],["Abbruch","1 Sekunde ohne Rückkanal"]
  ].map(([label,value]) => `<div class="metric"><span>${label}</span><b>${value}</b></div>`).join("") +
    '<div class="metric" id="counts"><span>Empfangen</span><b id="packets"></b></div>';

  function hide() {
    browserAttempt++;
    el("chat").hidden = true;
    viewer?.disconnect();
    screen?.close();
    screen = viewer = null;
    el("browser").replaceChildren();
  }

  async function show() {
    if (!current?.browser || !el("chat").hidden) return;
    const attempt = ++browserAttempt;
    el("chat").hidden = false;
    el("chatState").textContent = "Browser wird verbunden …";
    el("chat").scrollIntoView({block: "nearest"});
    const failed = () => {
      if (attempt === browserAttempt) {
        el("chatState").textContent = "Verbindung unterbrochen. Blende den Browser aus und öffne ihn erneut.";
      }
    };
    try {
      const ws = await open();
      if (attempt !== browserAttempt) return ws.close();
      screen = ws;
      ws.addEventListener("close", failed);
      if (ws.readyState > 1) return failed();
      viewer = new RFB(el("browser"), ws, {shared: true});
      viewer.scaleViewport = viewer.focusOnClick = true;
      viewer.addEventListener("connect", () => {
        if (attempt === browserAttempt) el("chatState").textContent = "";
      });
      viewer.addEventListener("disconnect", failed);
    } catch {
      failed();
    }
  }

  function send(action, event) {
    if (!current || event.detail > 1 || control?.readyState !== 1) return;
    if (action === "chat") {
      if (el("chat").hidden) show();
      else el("chat").scrollIntoView({block: "nearest"});
      return;
    }
    if (!current.actions.includes(action)) return;
    showOnStart = ["firefox", "chromium"].includes(action);
    control.send(JSON.stringify({action, revision: current.revision}));
  }

  function update(state) {
    const {scene, routes, levels, remainingMs, active, packets} = state;
    const changed = current?.scene !== scene || current.cause !== state.cause;
    current = state;
    const [step, title, intro, primary, action, error] = scene === "extra" && state.cause === "device" ? wrongDevice : pages[scene];
    if (changed) {
      el("track").innerHTML = ["Audio","Anmeldung","Voice","Testanruf"].map((label,i) => {
        const done = step > i || scene === "done";
        const now = !done && step === i;
        return `<li class="${done ? "complete" : now ? "current" : ""}"${now ? ' aria-current="step"' : ""}>
          <i>${done ? icon("yes") : i + 1}</i>${label}</li>`;
      }).join("");
      el("title").textContent = title;
      el("title").className = error ? "bad" : "";
      el("intro").textContent = intro;
      el("go").hidden = !action;
      el("go").className = action === "stop" ? "primary danger" : "primary";
      el("go").innerHTML = icon(({stop:"stop", call:"phone", check:"sound"})[action] || "next") + primary;
      el("go").onclick = e => send(action, e);
      el("alt").textContent = state.browser ? "Zum Chat" : "Erneut prüfen";
      el("alt").onclick = e => send(state.browser ? "chat" : "check", e);
    }
    el("go").disabled = action === "chat" ? !state.browser : !state.actions.includes(action);
    el("alt").hidden = state.browser ? action === "chat" : !state.actions.includes("firefox");
    el("chromium").hidden = !state.actions.includes("chromium");
    el("timer").textContent = scene === "live" ? "0:" + String(Math.ceil(remainingMs/1000)).padStart(2,"0") : "";
    el("progress").hidden = scene !== "live";
    el("fill").style.width = (100 - remainingMs / 100) + "%";
    el("counts").hidden = !packets && scene !== "live";
    el("packets").textContent = `${packets} Pakete · ${active} mit Signal`;
    routes.forEach((route,i) => {
      const ok = ["active","signal","sent","received","checked"].includes(route);
      const bad = ["inactive","drop","loss","brief","silent","check"].includes(route);
      const status = el("status"+i);
      status.className = "state" + (ok ? " ok" : bad ? " bad" : "");
      status.textContent = (ok ? "✓ " : "") + labels[route];
      el("wave"+i).setAttribute("d", levels[i].map((n,j) => {
        const h = Math.round(n*19/127) + 1;
        return `M${2+j*4} ${22-h}v${2*h}`;
      }).join(""));
    });
    if (!state.browser && !el("chat").hidden) hide();
    if (showOnStart && state.browser) show();
    showOnStart = false;
  }

  function disconnected() {
    clearTimeout(timer);
    current = null;
    showOnStart = false;
    hide();
    el("notice").hidden = el("retry").hidden = false;
    el("controls").hidden = true;
    el("notice").textContent = "Telefon ist nicht verbunden. Ein laufender Test endet nach spätestens zehn Sekunden Messzeit.";
  }

  async function connect() {
    if (disposed || opening) return;
    opening = true;
    el("retry").hidden = true;
    el("notice").textContent = "Telefon wird verbunden …";
    try {
      const ws = await open();
      if (disposed) return ws.close();
      control = ws;
      timer = setTimeout(() => ws.close(), 10000);
      if (ws.readyState > 1) return disconnected();
      const start = () => ws.send("palaia.phone/v1");
      if (ws.readyState === 1) start();
      else ws.addEventListener("open", start, {once:true});
      ws.addEventListener("message", event => {
        if (disposed || ws !== control || typeof event.data !== "string") return;
        try {
          const state = JSON.parse(event.data);
          if (!valid(state)) return ws.close();
          clearTimeout(timer);
          el("notice").hidden = true;
          el("controls").hidden = false;
          update(state);
        } catch {
          ws.close();
        }
      });
      ws.addEventListener("close", () => {
        if (!disposed && ws === control) disconnected();
      });
    } catch {
      disconnected();
    } finally {
      opening = false;
    }
  }

  el("hide").onclick = hide;
  el("chromium").onclick = e => send("chromium", e);
  el("retry").onclick = connect;
  connect();
  return () => {
    disposed = true;
    clearTimeout(timer);
    hide();
    control?.close();
    box.remove();
  };
}
