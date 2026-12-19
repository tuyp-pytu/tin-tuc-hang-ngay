const $ = (s) => document.querySelector(s);
const audio = $("#audio");
const SPEEDS = [1, 1.25, 1.5, 1.75, 2, 0.75];
let episodes = [];
let current = null;

function fmtDur(sec) {
  const m = Math.floor(sec / 60), s = String(sec % 60).padStart(2, "0");
  return `${m}:${s}`;
}

function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  Object.entries(attrs).forEach(([k, v]) => (k === "class" ? (n.className = v) : n.setAttribute(k, v)));
  kids.flat().forEach((k) => n.append(k));
  return n;
}

function show(ep, autoplay = false) {
  current = ep;
  $("#now").hidden = false;
  $("#now-date").textContent = ep.date_label;
  $("#now-title").textContent = ep.title;
  $("#now-desc").textContent = ep.description;
  $("#script").textContent = ep.script;
  $("#download").href = ep.audio;
  $("#download").setAttribute("download", `tin-tuc-${ep.date}.mp3`);
  audio.src = ep.audio;
  const saved = +localStorage.getItem("pos:" + ep.date) || 0;
  audio.addEventListener("loadedmetadata", () => { if (saved && saved < audio.duration - 5) audio.currentTime = saved; }, { once: true });
  audio.playbackRate = +localStorage.getItem("speed") || 1;

  const ol = $("#stories");
  const LABEL = { vn: "Tin nóng / Chính trị – Xã hội", world: "Chính trị thế giới" };
  let lastSection = null, n = 0;
  const rows = [];
  (ep.stories || []).forEach((s) => {
    if (s.section && s.section !== lastSection) {
      rows.push(el("li", { class: "section" }, LABEL[s.section] || s.section));
      lastSection = s.section;
    }
    rows.push(el("li", { value: ++n },
      el("div", { class: "cat" }, s.category || ""),
      el("strong", {}, s.headline),
      el("div", {}, s.summary),
      (s.experts || []).length ? el("div", { class: "experts" }, s.experts.map((x) => el("div", {}, "💬 " + x))) : "",
      el("div", { class: "src" }, (s.sources || []).map((x) =>
        el("a", { href: x.url, target: "_blank", rel: "noopener" }, x.name + " ↗")))
    ));
  });
  ol.replaceChildren(...rows);

  document.querySelectorAll(".list button").forEach((b) => b.classList.toggle("active", b.dataset.date === ep.date));
  if ("mediaSession" in navigator) {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: ep.title, artist: "Tin tức hằng ngày", album: ep.date_label,
      artwork: [{ src: "icons/icon-512.png", sizes: "512x512", type: "image/png" }],
    });
  }
  history.replaceState(null, "", "#" + ep.date);
  if (autoplay) audio.play().catch(() => {});
}

function renderList() {
  const ul = $("#list");
  if (!episodes.length) {
    ul.replaceChildren(el("li", { class: "muted" }, "Chưa có tập nào. Tập đầu tiên sẽ xuất hiện sau 9 giờ sáng."));
    return;
  }
  ul.replaceChildren(...episodes.map((ep) => {
    const b = el("button", { "data-date": ep.date },
      el("span", {}, ep.title),
      el("span", { class: "d" }, `${ep.date.split("-").reverse().join("/")} · ${fmtDur(ep.duration)}`));
    b.onclick = () => { show(ep, true); window.scrollTo({ top: 0, behavior: "smooth" }); };
    return el("li", {}, b);
  }));
}

async function load() {
  try {
    const r = await fetch("episodes.json", { cache: "no-cache" });
    episodes = await r.json();
  } catch {
    episodes = [];
  }
  renderList();
  const want = location.hash.slice(1);
  const ep = episodes.find((e) => e.date === want) || episodes[0];
  if (ep) show(ep);
}

// Điều khiển
document.querySelectorAll("[data-skip]").forEach((b) =>
  (b.onclick = () => (audio.currentTime = Math.max(0, audio.currentTime + +b.dataset.skip))));
const speedBtn = $("#speed");
const setSpeedLabel = () => (speedBtn.textContent = `Tốc độ ${audio.playbackRate}×`);
speedBtn.onclick = () => {
  const i = SPEEDS.indexOf(audio.playbackRate);
  audio.playbackRate = SPEEDS[(i + 1) % SPEEDS.length];
  localStorage.setItem("speed", audio.playbackRate);
  setSpeedLabel();
};
audio.addEventListener("ratechange", setSpeedLabel);
audio.addEventListener("timeupdate", () => current && localStorage.setItem("pos:" + current.date, audio.currentTime | 0));
audio.addEventListener("ended", () => current && localStorage.removeItem("pos:" + current.date));
if ("mediaSession" in navigator) {
  navigator.mediaSession.setActionHandler("seekbackward", () => (audio.currentTime -= 15));
  navigator.mediaSession.setActionHandler("seekforward", () => (audio.currentTime += 30));
}

// Cài đặt ứng dụng (PWA)
let deferred;
window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  deferred = e;
  $("#install").hidden = false;
});
$("#install").onclick = async () => {
  if (!deferred) return;
  deferred.prompt();
  await deferred.userChoice;
  deferred = null;
  $("#install").hidden = true;
};
const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent);
const standalone = matchMedia("(display-mode: standalone)").matches || navigator.standalone;
if (isIOS && !standalone && !localStorage.getItem("iosHintClosed")) {
  $("#ios-hint").hidden = false;
  $("#ios-hint .x").onclick = () => { $("#ios-hint").hidden = true; localStorage.setItem("iosHintClosed", 1); };
}
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js");

load();
