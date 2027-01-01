"use strict";
const D = JSON.parse(document.getElementById("data").textContent), T = D.ui.page;
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const e = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const fill = (s, o) => s.replace(/\{(\w+)\}/g, (_, k) => o[k]);
const web = u => /^https?:\/\//i.test(u || "") ? u : "#";
const BY = new Map(D.posts.map(p => [p.id, p]));

/* simple line icons, drawn for this page */
const P = {
 like: '<path d="M7 11v9H4v-9zM7 11l4-8c1.5 0 2.500 1 2.500 2.500V9H19a2 2 0 0 1 2 2.300l-1.200 7a2 2 0 0 1-2 1.700H7"/>',
 dislike: '<path d="M17 13V4h3v9zM17 13l-4 8c-1.500 0-2.500-1-2.500-2.500V15H5a2 2 0 0 1-2-2.300l1.200-7A2 2 0 0 1 6.200 4H17"/>',
 cmt: '<path d="M20.500 12a8.500 8.500 0 1 0-3.700 7l3.700 1.200-1.200-3.700a8.400 8.400 0 0 0 1.200-4.500z"/>',
 share: '<path d="M14 5l7 6.500L14 18v-4c-5 0-8 1.500-10.500 5C4 13 7.500 9.500 14 9z"/>',
 send: '<path d="M21 3 10 14M21 3l-6.500 18L10 14 3 9.500z"/>',
 rep: '<path d="M17 3l3.500 3.500L17 10M20 6.500H7a3 3 0 0 0-3 3V12M7 21l-3.500-3.500L7 14M4 17.500h13a3 3 0 0 0 3-3V12"/>',
 heart: '<path d="M12 20.500C5 15.500 2.500 12 2.500 8.500A5 5 0 0 1 12 6.300a5 5 0 0 1 9.500 2.200c0 3.500-2.500 7-9.500 12z"/>',
 star: '<path d="M12 3l2.700 5.800 6.300.8-4.600 4.300 1.200 6.200L12 17l-5.600 3.100 1.200-6.200L3 9.600l6.300-.8z"/>',
 save: '<path d="M5.500 3.500h13v17L12 14.500l-6.500 6z"/>', up: '<path d="M12 4l7 8h-4v8H9v-8H5z"/>', down: '<path d="M12 20l7-8h-4V4H9v8H5z"/>',
 globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
 play: '<path d="M7 4v16l13-8z"/>', note: '<path d="M9 18V5l11-2v13"/><circle cx="6.500" cy="18" r="2.500"/><circle cx="17.500" cy="16" r="2.500"/>',
 multi: '<rect x="4" y="8" width="12" height="12" rx="2"/><path d="M8 4h10a2 2 0 0 1 2 2v10"/>', dots: '<path d="M5 12h.01M12 12h.01M19 12h.01"/>',
 link: '<path d="M10 14a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-5.700-5.700l-1 1M14 10a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 5.700 5.700l1-1"/>'
};
const I = (n, c = "") => `<svg class="i ${c}" viewBox="0 0 24 24" aria-hidden="true">${P[n]}</svg>`;

/* helpers */
const m = p => D.mock[p.lang] || D.mock.en || Object.values(D.mock)[0];
const who = p => D.brand[p.platform];
const day = p => p.date ? new Intl.DateTimeFormat(p.lang, { month: "short", day: "numeric" }).format(new Date(p.date + "T12:00")) : m(p).now;
const src = k => D.files[k];
const img = (k, alt = "", attr = "") => src(k) ? `<img src="${e(src(k))}" alt="${e(alt)}" decoding="async" ${attr}>` : `<span class="gone">${e(T.missing)}</span>`;
const av = (p, s, cls = "") => who(p).avatar ? `<img class="av ${cls}" src="${e(src(who(p).avatar))}" width="${s}" height="${s}" alt="">` : `<span class="av ${cls}" style="width:${s}px;height:${s}px"></span>`;
const SHORTEN = { x: 1, threads: 1, bluesky: 1, mastodon: 1 }, NOLINK = { instagram: 1, tiktok: 1, snapchat: 1 }, NOTAG = { "google-business": 1, reddit: 1, whatsapp: 1 };
const RX = /(https?:\/\/[^\s<>"“”]+)|((?<![\p{L}\p{N}\p{M}_&\/])#[\p{L}\p{N}\p{M}_]*[\p{L}\p{M}_][\p{L}\p{N}\p{M}_]*)|((?<![\p{L}\p{N}_.\/])@[\p{L}\p{N}_](?:[\p{L}\p{N}_.@-]*[\p{L}\p{N}_])?)/gu;
/* escapes everything, then marks links, hashtags and mentions */
function rich(s, p) {
 let out = "", at = 0;
 for (const x of String(s ?? "").matchAll(RX)) {
  let t = x[0];
  if (x[1]) t = t.replace(/[.,;:!?)\]}'"…]+$/, "");
  out += e(s.slice(at, x.index));
  at = x.index + t.length;
  if (x[1]) {
   let show = t;
   if (SHORTEN[p.platform]) { show = t.replace(/^https?:\/\/(www\.)?/, ""); if (show.length > 30) show = show.slice(0, 28) + "…"; }
   out += NOLINK[p.platform] ? e(t) : `<a class="h" href="${e(web(t))}" target="_blank" rel="noopener noreferrer">${e(show)}</a>`;
  } else out += NOTAG[p.platform] ? e(t) : `<span class="h">${e(t)}</span>`;
 }
 return out + e(s.slice(at));
}
/* the text, cut where the platform is likely to fold it */
function text(p, word, pre = "") {
 if (!p.body && !pre) return "";
 const cut = p.fold != null;
 return `<div class="txt" dir="auto" lang="${e(p.lang)}">${pre}<span>${rich(cut ? p.fold : p.body, p)}${cut ? ` <button class="more" data-more="${e(p.id)}">${e(word)}</button>` : ""}</span></div>`;
}
const vid = (p, attr = "controls") => p.video && src(p.video) ? `<video ${attr} playsinline preload="none" ${p.poster ? `poster="${e(src(p.poster))}"` : ""} src="${e(src(p.video))}"></video>`
 : p.poster ? img(p.poster) : `<span class="gone">${e(T.missing)}</span>`;
const tile = (p, i, extra = "") => `<button data-box="${i}" aria-label="${e(p.alts[i] || T.open)}">${img(p.pics[i], "")}${extra}</button>`;
function collage(p, max = 5) {
 const n = p.pics.length, k = Math.min(n, max);
 return n ? `<div class="col c${k} m${k}">${p.pics.slice(0, k).map((_, i) => tile(p, i, i == k - 1 && n > k ? `<span class="n">+${n - k + 1}</span>` : "")).join("")}</div>` : "";
}
function carousel(p, badge, style = "") {
 const n = p.pics.length;
 return `<div class="car" ${style}><div class="tr" tabindex="0">${p.pics.map((k, i) => img(k, p.alts[i])).join("")}</div>${n > 1 ? `${badge ? `<span class="no">1/${n}</span>` : ""}<button class="pv" hidden aria-label="${e(T.previous)}">‹</button><button class="nx" aria-label="${e(T.next)}">›</button>` : ""}</div>`;
}
const dots = p => p.pics.length > 1 && !p.hasVideo ? `<div class="dots">${p.pics.map((_, i) => `<i class="${i ? "" : "on"}"></i>`).join("")}</div>` : "";
function card(p, cls = "") {
 const c = p.page && D.cards[p.page];
 if (!c) return "";
 const pic = c.img ? img(c.img) : c.title ? "" : `<span class="gone">${e(T.noCard)}</span>`;
 return `<a class="lp ${cls}" href="${e(web(p.link))}" target="_blank" rel="noopener noreferrer">${pic}<span dir="auto"><small>${e(c.host)}</small><b>${e(c.title || c.host)}</b>${c.description ? `<em>${e(c.description)}</em>` : ""}</span></a>`;
}
/* a post without pictures shows the preview of its link */
const attached = (p, cls) => !p.pics.length && !p.hasVideo && !p.comment.includes(p.link || "\0") ? card(p, cls) : "";
const media = p => p.hasVideo ? vid(p) : collage(p);
const act = (p, list) => `<div class="act">${list.map(([i, k]) => `<span>${I(i)}${k ? e(m(p)[k]) : ""}</span>`).join("")}</div>`;
const thread = (p, size, tag, line) => p.comment ? `<div class="cm">${av(p, size)}<div><div class="bub"><b>${e(who(p).name)}${tag}</b><span class="txt" dir="auto">${rich(p.comment, p)}</span></div>${p.link && p.comment.includes(p.link) ? card(p) : ""}<div class="sub">${line.map(k => `<span>${e(m(p)[k])}</span>`).join("")}</div></div></div>` : "";

/* 9:16 screens */
function phone(p) {
 const M = m(p), story = p.format == "story", tt = p.platform == "tiktok", name = who(p).handle || who(p).name;
 const back = p.hasVideo ? vid(p, "loop") + `<button class="play" aria-label="${e(T.play)}">${I("play", "f")}</button>` : p.pics.length ? carousel(p, 0) : `<span class="gone">${e(T.missing)}</span>`;
 if (story) return `<div class="ph">${back}<div class="shade t"></div><div class="stop"><i></i><div class="row">${av(p, 34)}<b>${e(p.platform == "facebook" ? who(p).name : name)}</b><small>${e(day(p))}</small>${I("dots")}</div></div>${!p.noText && p.body ? `<div class="onecap" dir="auto">${e(p.body)}</div>` : ""}${p.link ? `<a class="sticker" href="${e(web(p.link))}" target="_blank" rel="noopener noreferrer">${I("link")}${e(p.button || (D.cards[p.page] || {}).host || M.link)}</a>` : ""}<div class="foot"><span>${e(M.message)}</span>${p.platform == "snapchat" ? "" : I("heart")}${I("send")}</div></div>`;
 const short = p.format == "short";
 const rail = tt ? `<span class="plus">${av(p, 46)}</span>${I("heart")}${I("cmt")}${I("save")}${I("share")}` : short ? I("like") + I("dislike") + I("cmt") + I("share") + I("rep") : I("heart") + I("cmt") + I("rep") + I("send") + I("dots");
 const top = tt ? `<div class="shade t"></div><div class="top"><span>${e(M.following)}</span><span>${e(M.forYou)}</span></div>` : "";
 const line = tt ? `<div class="nm">${e(who(p).name)}</div>` : `<div class="nm row">${av(p, 32)}${e(short ? "@" + name : name)}<em>${e(short ? M.subscribe : M.follow)}</em></div>`;
 const head = p.headline ? `<div class="txt" dir="auto"><b>${rich(p.headline, p)}</b></div>` : "";
 return `<div class="ph">${back}<div class="shade"></div>${top}<div class="rail">${rail}</div><div class="cap">${dots(p)}${line}${head}${short ? "" : text(p, "… " + M.more)}<div class="snd">${I("note")}${e(M.sound)}</div></div></div>`;
}
/* short text networks */
function micro(p) {
 const w = who(p), at = w.handle ? "@" + w.handle : "", x = p.platform, mast = x == "mastodon";
 const pics = p.hasVideo ? `<div class="media">${vid(p)}</div>` : !p.pics.length ? "" : x == "threads" && p.pics.length > 1 ? `<div class="strip">${p.pics.map((k, i) => img(k, p.alts[i])).join("")}</div>` : `<div class="media">${collage(p, 4)}</div>`;
 const icons = { x: ["cmt", "rep", "heart", "save", "share"], threads: ["heart", "cmt", "rep", "send"], bluesky: ["cmt", "rep", "heart", "dots"], mastodon: ["cmt", "rep", "star", "save", "dots"] }[x];
 const inner = text(p, m(p).more) + pics + attached(p) + `<div class="act">${icons.map(i => I(i)).join("")}</div>`;
 if (mast) return `<div class="card micro"><div class="top2">${av(p, 46)}<div class="grow"><b>${e(w.name)}</b><small>${e(at)}</small></div><small>${e(day(p))}</small></div>${inner}</div>`;
 const line = x == "threads" ? `<b>${e(w.handle || w.name)}</b><small>${e(day(p))}</small>` : `<b>${e(w.name)}</b><small>${e(at)}</small><small>· ${e(day(p))}</small>`;
 return `<div class="card micro">${av(p, 40)}<div><div class="who">${line}</div>${inner}</div></div>`;
}
function chat(p) {
 const tg = p.platform == "telegram", w = who(p);
 return `<div class="card chat"><div class="hd row">${av(p, 40)}<div><b>${e(w.name)}</b><small>${e(m(p).channel)}</small></div></div><div class="wall"><div class="day">${e(day(p))}</div><div class="msg">${tg ? `<div class="from">${e(w.name)}</div>` : ""}${tg ? "" : attached(p)}${media(p)}${text(p, m(p).readMore)}${tg ? attached(p) : ""}</div></div></div>`;
}
const V = {
 facebook: p => `<div class="card"><div class="hd row">${av(p, 40)}<div><div class="nm">${e(who(p).name)}</div><div class="mt">${e(day(p))} · ${I("globe")}</div></div></div><div class="body">${text(p, "… " + m(p).seeMore)}</div>${media(p)}${attached(p, "full")}${act(p, [["like", "like"], ["cmt", "comment"], ["share", "share"]])}${thread(p, 32, "", ["now", "like", "reply"])}</div>`,
 linkedin: p => `<div class="card"><div class="hd row">${av(p, 48)}<div><div class="nm">${e(who(p).name)}</div><div class="mt">${e(day(p))} • ${I("globe")}</div></div></div><div class="body">${text(p, "…" + m(p).more)}</div>${media(p)}${attached(p, "full")}${act(p, [["like", "like"], ["cmt", "comment"], ["rep", "repost"], ["send", "send"]])}${thread(p, 32, `<span class="au">${e(m(p).author)}</span>`, ["like", "reply"])}</div>`,
 instagram: p => { const n = who(p).handle || who(p).name;
  return `<div class="card"><div class="hd row">${av(p, 32)}<span class="nm">${e(n)}</span><small>• ${e(day(p))}</small></div>${p.hasVideo ? vid(p) : p.pics.length ? carousel(p, 1, `style="aspect-ratio:${+p.shape || 1}"`) : `<span class="gone">${e(T.missing)}</span>`}<div class="ic">${I("heart")}${I("cmt")}${I("rep")}${I("send")}${dots(p)}${I("save")}</div><div class="body">${text(p, "… " + m(p).more, `<b>${e(n)}</b> `)}</div><div class="dt">${e(day(p))}</div></div>`; },
 google: p => `<div class="card"><div class="hd row">${av(p, 40)}<div><div class="nm">${e(who(p).name)}</div><div class="mt">${e(day(p))}</div></div></div>${p.hasVideo ? vid(p) : p.pics.length ? img(p.pics[0], p.alts[0], 'class="pic" data-box="0"') : ""}<div class="body">${text(p, "… " + m(p).more)}</div><div class="ft">${p.link ? `<a class="cta" href="${e(web(p.link))}" target="_blank" rel="noopener noreferrer">${e(p.button || m(p).learnMore)}</a>` : "<span></span>"}${I("share")}</div></div>`,
 pin: p => { const h = (D.cards[p.page] || {}).host, pic = p.hasVideo ? vid(p) : carousel(p, 0);
  return `<div class="pins"><div><small>${e(T.tile)}</small><div class="pin1">${img(p.poster || p.pics[0])}<div class="t" dir="auto">${e(p.headline)}</div></div></div><div><small>${e(T.opened)}</small><div class="card pin2">${pic}<div class="in"><div class="btns">${I("share")}${h ? `<a href="${e(web(p.link))}" target="_blank" rel="noopener noreferrer">${e(m(p).visit)}</a>` : ""}<b>${e(m(p).save)}</b></div>${h ? `<small>${e(h)}</small>` : ""}<h2 dir="auto">${e(p.headline)}</h2>${text(p, m(p).more)}<div class="row">${av(p, 32)}<b>${e(who(p).name)}</b></div></div></div></div></div>`; },
 youtube: p => `<div class="card"><div class="player">${vid(p)}</div><h2 dir="auto">${rich(p.headline, p)}</h2><div class="hd row">${av(p, 40)}<b>${e(who(p).name)}</b><span class="sbs">${e(m(p).subscribe)}</span></div><div class="desc"><small>${e(day(p))}</small>${text(p, "…" + m(p).more)}</div></div>`,
 ytpost: p => `<div class="card ytpost">${av(p, 40)}<div><div class="who"><b>${e(who(p).name)}</b><small>${e(day(p))}</small></div>${text(p, m(p).readMore)}${p.hasVideo ? vid(p) : p.pics.length ? carousel(p, 1) : attached(p)}<div class="act">${I("like")}${I("dislike")}${I("cmt")}${I("share")}</div></div></div>`,
 reddit: p => `<div class="card"><div class="row who">${av(p, 32)}<div><b>${e(p.community || "r/…")}</b><small>u/${e(who(p).handle || who(p).name)} · ${e(day(p))}</small></div></div><h2 dir="auto">${e(p.headline)}</h2>${text(p, m(p).readMore)}${p.hasVideo ? vid(p) : p.pics.length ? carousel(p, 1) : ""}${attached(p)}<div class="act"><span>${I("up")}${I("down")}</span><span>${I("cmt")}</span><span>${I("share")}${e(m(p).share)}</span></div></div>`,
 phone, micro, chat
};

/* notes beside the post */
const ORIGIN = { own: T.own, client: T.client, stock: T.stock, website: T.websitePicture, drawn: T.drawn, ai: T.ai, unknown: T.unknown };
const chip = (k, t) => `<span class="k ${e(k)}">${e(t)}</span>`;
const label = r => r.how ? `${T[r.k]}, ${T[r.how]}` : T[r.k];
const from = r => (r.how ? `<small>${e(T.source)}: ${e(r.src)}</small>` : "") + (r.orig ? `<small dir="auto">${e(T.original)}: “${e(r.orig)}”</small>` : "") + (r.numbers ? `<small class="warnline">${e(fill(T.numbers, { n: r.numbers.join(", ") }))}</small>` : "");
function rows(list) {
 const g = [];
 for (const r of list) { const l = g[g.length - 1]; l && !r.how && l.k == r.k ? l.s += " " + r.s : g.push({ ...r }); }
 return g.map(r => `<p dir="auto">${chip(r.k, label(r))}${e(r.s)}${from(r)}</p>`).join("");
}
function picNote(x, i, n) {
 const extra = (x.mark == "ai_edited" ? chip("ai", T.aiEdited) : "") + (x.mark == "credentials" ? chip("credentials", T.credentials) : "");
 const why = x.why.length ? `${T.markFound}: ${x.why.join("; ")}` : x.origin == "ai" ? T.markNone : "";
 return `<p>${n > 1 ? i + 1 + ". " : ""}${chip(x.origin, ORIGIN[x.origin])}${extra}${e(x.name)}${x.credit ? `<small>${e(T.credit)}: ${e(x.credit)}</small>` : ""}${x.camera ? `<small>${e(T.camera)}: ${e(x.camera)}</small>` : ""}${why ? `<small>${e(why)}</small>` : ""}${x.mark == "credentials" ? `<small>${e(T.openCredentials)}</small>` : ""}${x.original ? `<small>${e(T.originalFile)}: ${e(x.original)}</small>` : ""}<small>${e(x.done.length ? T.changes + ": " + x.done.join("; ") : T.noChanges)}</small>${x.warn.map(w => `<small class="warnline">${e(w)}</small>`).join("")}</p>${x.words ? `<p>${e(T.onPicture)}:</p>${rows(x.words)}` : ""}`;
}
const part = (p, k) => ({ body: p.body, headline: p.headline, comment: p.comment, link: p.link, alt: p.alts.filter(Boolean).join("\n") })[k];
function notes(p) {
 if (!D.withNotes) return "";
 const l = p.log, bad = p.checks.filter(c => c[0] == "FAIL" || c[0] == "WARN"), rest = p.checks.filter(c => !bad.includes(c)), u = p.use;
 const list = c => c.map(([k, t]) => `<p>${chip(k == "OK" ? "pass" : k, k)}${e(t)}</p>`).join("");
 const copies = [["body", T.copyText], ["headline", T.copyTitle], ["comment", T.copyComment], ["link", T.copyLink], ["alt", T.copyAlt]].filter(([k]) => part(p, k));
 const pics = l ? l.pictures.map((x, i) => picNote(x, i, l.pictures.length)) : [];
 return `<aside class="src" aria-label="${e(T.notesFor)}">
${p.notes.length ? `<div class="${p.status == "question" ? "ask" : ""}"><h3>${e(p.status == "question" ? T.asks : T.remarks)}</h3><ul>${p.notes.map(n => `<li dir="auto">${e(n)}</li>`).join("")}</ul></div>` : ""}
<div class="copy"><span>${e(T.copy)}:</span>${copies.map(([k, t]) => `<button data-copy="${k}">${e(t)}</button>`).join("")}</div>
<h3>${e(T.checks)}</h3><p>${e(u[1] ? fill(T.used, { n: u[0], max: (u[2] ? "≈" : "") + u[1] }) : fill(T.usedOnly, { n: u[0] }))}</p>${bad.length ? list(bad) : `<p>${chip("pass", T.allFine)}</p>`}${rest.length ? `<details><summary>${e(fill(T.passed, { n: rest.length }))}</summary>${list(rest)}</details>` : ""}
${p.stale ? `<p class="warnline">${e(T.stale)}</p>` : ""}${!l ? `<p>${e(T.noNotes)}</p>` : `${l.headline.length ? `<h3>${e(T.title2)}</h3>${rows(l.headline)}` : ""}${l.text.length ? `<h3>${e(T.text)}</h3>${rows(l.text)}` : ""}${l.comment.length ? `<h3>${e(T.comment)}</h3>${rows(l.comment)}` : ""}${pics.length ? `<h3>${e(l.video ? T.cover : pics.length > 1 ? T.pictures : T.picture)}</h3>${pics.slice(0, 2).join("")}${pics.length > 2 ? `<details><summary>${e(fill(T.morePictures, { n: pics.length - 2 }))}</summary>${pics.slice(2).join("")}</details>` : ""}` : ""}${l.video ? `<h3>${e(T.video)}</h3>${picNote(l.video, 0, 1)}` : ""}`}
${p.posted ? `<p><a href="${e(web(p.posted))}" target="_blank" rel="noopener noreferrer">${e(T.seePost)}</a></p>` : ""}</aside>`;
}
const KEY = !D.withNotes ? "" : `<details class="key" ${innerWidth > 700 ? "open" : ""}><summary>${e(T.keyHead)}</summary><div>${[["document", "keyDocument"], ["new", "keyNew"], ["website", "keyWebsite"], ["draft", "keyDraft"], ["ai", "keyAi"], ["unknown", "keyUnknown"], ...(D.posts.some(p => p.log && p.log.text.some(r => r.k == "unchecked")) ? [["unchecked", "keyUnchecked"]] : [])].map(([k, t]) => `<p>${chip(k, T[k])}${e(T[t])}</p>`).join("")}<p>${e(T.keyMock)}</p></div></details>`;

/* filters; the state is kept in the address so that a view can be reopened */
const texts = p => p.log ? [...p.log.text, ...p.log.headline, ...p.log.comment] : [], files = p => p.log ? [...p.log.pictures, ...(p.log.video ? [p.log.video] : [])] : [];
const HAS = {
 ai: p => files(p).some(x => x.origin == "ai" || x.mark == "ai_edited"), document: p => texts(p).some(r => r.k == "document"), website: p => texts(p).some(r => r.k == "website"),
 draft: p => texts(p).some(r => r.k == "draft"), new: p => texts(p).some(r => r.k == "new"), unknown: p => files(p).some(x => x.origin == "unknown"), problem: p => p.checks.some(c => c[0] == "FAIL")
};
const used = f => [...new Set(D.posts.map(f))];
const start = new URLSearchParams(location.hash.slice(1));
const S = { c: start.get("c") ?? (D.posts.length > 60 ? D.posts[0].platform : ""), s: start.get("s") || "", l: start.get("l") || "", t: start.get("t") || "", h: start.get("h") || "", q: start.get("q") || "", notes: start.get("notes") ?? "1" };
if (S.c && !D.names[S.c]) S.c = "";
const select = (id, name, first, list) => list.length < 2 && id != "h" ? "" : `<select id="${id}" aria-label="${e(name)}"><option value="">${e(first)}</option>${list.map(([k, v]) => `<option value="${e(k)}">${e(v)}</option>`).join("")}</select>`;
const langName = l => { try { return new Intl.DisplayNames([document.documentElement.lang], { type: "language" }).of(l); } catch { return l; } };
const topics = [...new Map(D.posts.map(p => [p.topic, p.title]))].filter(([k]) => D.posts.filter(p => p.topic == k).length > 1);
$("#bar").innerHTML = `<div class="tabs" role="group">${[["", T.all], ...Object.keys(D.names).filter(k => used(p => p.platform).includes(k)).map(k => [k, D.names[k]])].map(([k, v]) => `<button data-c="${e(k)}">${e(v)}</button>`).join("")}</div>`
 + (D.withNotes ? select("s", T.status, T.anyStatus, ["ready", "question", "posted"].filter(k => used(p => p.status).includes(k)).map(k => [k, T[k]])) : "")
 + select("l", T.language, T.anyLanguage, used(p => p.lang).map(k => [k, langName(k)])) + (topics.length ? select("t", T.topic, T.anyTopic, [...topics, ["", ""]].slice(0, Math.max(2, topics.length))) : "")
 + (D.withNotes ? select("h", T.content, T.anyContent, Object.keys(HAS).filter(k => D.posts.some(HAS[k])).map(k => [k, T["has" + k[0].toUpperCase() + k.slice(1)]])) : "")
 + `<input type="search" id="q" placeholder="${e(T.search)}" aria-label="${e(T.search)}">` + (D.withNotes ? `<label><input type="checkbox" id="notes"> ${e(T.showNotes)}</label>` : "") + `<span id="count" role="status"></span>`;
for (const k of ["s", "l", "t", "h", "q"]) if ($("#" + k)) $("#" + k).value = S[k];
if ($("#notes")) $("#notes").checked = S.notes == "1";

const fold = s => String(s).normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
const pick = () => D.posts.filter(p => (!S.c || p.platform == S.c) && (!S.s || p.status == S.s) && (!S.l || p.lang == S.l) && (!S.t || p.topic == S.t) && (!S.h || !HAS[S.h] || HAS[S.h](p))
 && (!S.q || fold([p.title, p.headline, p.body, p.comment, p.id].join("\n")).includes(fold(S.q))));
function draw() {
 document.body.classList.toggle("clean", S.notes != "1" || !D.withNotes);
 $$("[data-c]").forEach(b => { const on = b.dataset.c === S.c; b.setAttribute("aria-pressed", on); if (on) b.parentNode.scrollLeft = b.offsetLeft - 60; });
 const L = pick(), feed = L.filter(p => p.format != "story" && (p.poster || p.pics[0]));
 $("#count").textContent = L.length == 1 ? T.one : fill(T.many, { n: L.length });
 const newest = [...feed].sort((a, b) => (b.date || "9").localeCompare(a.date || "9"));
 const grid = (S.c == "instagram" || S.c == "tiktok") && feed.length > 2 ? `<section class="grid"><h2>${e(T.grid)}</h2><div>${newest.map(p => `<button data-go="${e(p.id)}" aria-label="${e(p.title)}">${img(p.poster || p.pics[0])}${p.hasVideo ? I("play", "f") : p.pics.length > 1 ? I("multi") : ""}</button>`).join("")}</div></section>` : "";
 $("#main").innerHTML = KEY + grid + L.map(p => `<article class="item ${e(p.platform)}" id="${e(p.id)}"><div class="tag"><b>${e(p.title)}</b><span>${e(D.names[p.platform])}${/^(post|pin|video)$/.test(p.format) ? "" : " " + e(p.format)} · ${e(p.date || T.noDate)}${used(x => x.lang).length > 1 ? " · " + e(langName(p.lang)) : ""}</span>${p.status ? chip(p.status, T[p.status]) : ""}</div><div class="pair"><div class="mock">${V[p.layout](p)}</div>${notes(p)}</div></article>`).join("") + (L.length ? "" : `<p>${e(T.none)}</p>`);
 $$(".tr").forEach(r => r.addEventListener("scroll", () => {
  const i = Math.round(r.scrollLeft / r.clientWidth), c = r.parentNode, n = r.children.length;
  $$(".dots i", r.closest(".item")).forEach((d, k) => d.classList.toggle("on", k == i));
  if ($(".no", c)) $(".no", c).textContent = `${i + 1}/${n}`;
  if ($(".nx", c)) { $(".nx", c).hidden = i == n - 1; $(".pv", c).hidden = !i; }
 }, { passive: true }));
}
function change(k, v) {
 S[k] = v;
 const h = new URLSearchParams(Object.entries(S).filter(([a, b]) => a == "notes" ? b != "1" : b || a == "c" && D.posts.length > 60));
 try { history.replaceState(null, "", "#" + h); } catch { /* some viewers forbid it */ }
 draw();
}
for (const k of ["s", "l", "t", "h"]) if ($("#" + k)) $("#" + k).onchange = v => change(k, v.target.value);
$("#q").oninput = v => change("q", v.target.value);
if ($("#notes")) $("#notes").onchange = v => change("notes", v.target.checked ? "1" : "0");

/* large pictures, copying, carousels, video */
let bx = [], bi = 0, back = null;
const box = $("#box"), calm = matchMedia("(prefers-reduced-motion: reduce)");
/* a real dialog: the browser keeps Tab inside it and closes it on Escape */
box.addEventListener("close", () => back?.focus?.());
function show(i, at = ".x") {
 bi = (i + bx.length) % bx.length;
 const many = bx.length > 1 ? ` ${bi + 1}/${bx.length}` : "";
 box.setAttribute("aria-label", T.large + many);
 box.innerHTML = `${img(bx[bi].k, bx[bi].alt || T.large + many)}<button class="x" aria-label="${e(T.close)}">×</button>${bx.length > 1 ? `<button class="l" aria-label="${e(T.previous)}">‹</button><button class="r" aria-label="${e(T.next)}">›</button>` : ""}`;
 if (!box.open) box.showModal();
 $(at, box).focus();
}
async function copy(b, s) {
 try { await navigator.clipboard.writeText(s); } catch {
  const t = document.createElement("textarea"); t.value = s; t.style.cssText = "position:fixed;opacity:0"; document.body.append(t); t.select(); document.execCommand("copy"); t.remove(); b.focus();
 }
 const old = b.textContent; b.textContent = T.copied; setTimeout(() => { b.textContent = old; }, 1500);
}
document.addEventListener("click", v => {
 const b = v.target.closest("[data-c],[data-go],[data-box],[data-more],[data-copy],.nx,.pv,.play,#box");
 if (!b) return;
 const p = BY.get(b.closest(".item")?.id);
 if (b.dataset.c !== undefined) { change("c", b.dataset.c); scrollTo(0, 0); }
 else if (b.dataset.go) document.getElementById(b.dataset.go).scrollIntoView({ block: "center" });
 else if (b.dataset.box) { bx = p.pics.map((k, i) => ({ k, i, alt: p.alts[i] })).filter(x => src(x.k)); back = b; if (bx.length) show(Math.max(0, bx.findIndex(x => x.i == b.dataset.box))); }
 else if (b.dataset.copy) copy(b, part(p, b.dataset.copy));
 else if (b.dataset.more) { b.closest(".cap")?.classList.add("open"); b.parentNode.innerHTML = rich(p.body, p); }
 else if (b.matches(".nx,.pv")) { const r = $(".tr", b.parentNode); r.scrollBy({ left: (b.matches(".nx") ? 1 : -1) * r.clientWidth, behavior: calm.matches ? "auto" : "smooth" }); }
 else if (b.matches(".play")) { const w = $("video", b.parentNode); if (w) { if (w.paused) w.play().catch(() => {}); else w.pause(); b.classList.toggle("on", !w.paused); } }
 else if (v.target.matches(".l")) show(bi - 1, ".l"); else if (v.target.matches(".r")) show(bi + 1, ".r"); else box.close();
});
document.addEventListener("keydown", v => { if (!box.open || bx.length < 2) return; if (v.key == "ArrowLeft") show(bi - 1, ".l"); if (v.key == "ArrowRight") show(bi + 1, ".r"); });
addEventListener("hashchange", () => location.reload());
draw();
