const $ = (q) => document.querySelector(q),
  app = $("#app"),
  modal = $("dialog");
const esc = (v) =>
  String(v ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const date = (v) =>
  new Date(v).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }) + " IST";
let me, offers, sessions, page, timer;
function toast(msg) {
  const t = $("[role=status]");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => (t.hidden = true), 4500);
}
async function api(path, method = "GET", data) {
  const r = await fetch("/api/" + path + "/", {
    method,
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": $("[name=csrfmiddlewaretoken]").value,
    },
    body: JSON.stringify(data),
  });
  if (r.status === 204) return;
  const json = await r.json();
  if (!r.ok) throw Error(Object.values(json).flat().join(" "));
  return json;
}
const empty = (msg) => `<p class="empty">${msg}</p>`;
const btn = (text, action, id, cls = "") =>
  `<button class="${cls}" data-act="${action}" data-id="${id}">${text}</button>`;
const options = (values) =>
  values.map((v) => `<option>${esc(v)}</option>`).join("");
const input = (label, name, value = "", type = "text", max = 60) =>
  `<label>${label}<input required name="${name}" type="${type}" maxlength="${max}" value="${esc(value)}"></label>`;
function dialog(title, fields, submit, run) {
  modal.innerHTML = `<form><h2>${title}</h2>${fields}<p class="error"></p><div class="row"><button type="button" class="light">Back</button><button>${submit}</button></div></form>`;
  modal.querySelector(".light").onclick = () => modal.close();
  modal.querySelector("form").onsubmit = async (e) => {
    e.preventDefault();
    const button = e.submitter;
    button.disabled = true;
    try {
      await run(Object.fromEntries(new FormData(e.target)));
      modal.close();
      await load();
      toast("Changes saved");
    } catch (err) {
      modal.querySelector(".error").textContent = err.message;
    } finally {
      button.disabled = false;
    }
  };
  modal.showModal();
}
function card(o, own = false) {
  const art = {
    film: '<path d="M16 39h67v44H16zM16 39l-3-12 64-15 3 12zM15 50h67M26 24l10 9m8-13 10 9m8-13 10 9M24 49l8-10m11 10 8-10m11 10 8-10"/><path fill="currentColor" d="M44 58l15 9-15 8z"/>',
    language:
      '<path d="M14 18h57v41H42L25 72V59H14z" fill="var(--paper)"/><path d="M47 48h40v30H76v10L64 78H47z" fill="var(--tone)"/><path d="M28 48l9-21 9 21M32 41h10m16 17h17m-9-5v5m-5 1q2 10 14 12m-3-12q-2 10-14 12"/>',
    code: '<ellipse cx="49" cy="24" rx="29" ry="10"/><path d="M20 24v49c0 15 58 15 58 0V24M20 40c0 15 58 15 58 0M20 57c0 15 58 15 58 0M30 37l4 1m-4 16 4 1m-4 16 4 1"/>',
    design:
      '<path d="M12 18h75v58H12zM12 31h75M20 25h1m6 0h1m6 0h1M21 40h24v26H21zM52 41h23m-23 9h15"/><path d="M57 57l9 34 6-11 11 8 5-6-11-8 12-5z" fill="var(--paper)"/>',
    camera:
      '<path d="M10 32h20l7-10h24l7 10h21v45H10zM17 27h8m48 13h8M10 45h18m43 0h18"/><circle cx="50" cy="54" r="20"/><circle cx="50" cy="54" r="14"/><path d="M41 53q0-6 7-8"/>',
    music:
      '<path d="M40 65V25l40-10v42M40 36l40-10"/><ellipse cx="28" cy="68" rx="12" ry="9"/><ellipse cx="68" cy="59" rx="12" ry="9"/><path d="M20 27v15m-7-7h14m50 37v12m-6-6h12"/>',
    book: '<path d="M50 30Q35 17 11 22v52q24-5 39 7 15-12 39-7V22Q65 17 50 30v51M20 35l18 4m-18 7 18 4m22-10 18-4m-18 15 18-4"/>',
  };
  const key = /video|film/i.test(o.skill)
    ? "film"
    : {
        Code: "code",
        Design: "design",
        Photography: "camera",
        Languages: "language",
        Music: "music",
      }[o.category];
  const drawing = Object.hasOwn(art, key) ? key : "book";
  return `<article class="offer"><div class="print ${drawing}" aria-hidden="true"><svg viewBox="0 0 100 100">${art[drawing]}</svg></div>
  <div class="copy"><small>${esc(o.category)} &nbsp; / &nbsp; ${esc(o.level)}</small><h2>${esc(o.skill)}</h2>
  <p>${esc(o.description)}</p>
  <details><summary>With <b>@${esc(o.mentor)}</b> &nbsp; ${o.rating ? "★ " + o.rating : "New mentor"}</summary>${esc(o.college)} ${esc(o.bio)}${o.reviews.map((r) => `<p>★ ${r.rating} ${esc(r.comment)}</p>`).join("") || (!o.bio && !o.college ? "No reviews yet." : "")}</details></div>
  <footer>${own ? `<div class="row">${btn("+ Slot", "publish", o.id)}${btn("Edit", "edit", o.id, "light")}${btn("Archive", "archive", o.id, "light")}</div>${o.slots.map((s) => `<p>${date(s.start)} · ${s.minutes}m ${btn("Remove", "remove", s.id, "light")}</p>`).join("")}` : o.slots.length ? `<small>${date(o.slots[0].start)}</small>${btn("View slots · " + o.slots[0].minutes + " min →", "book", o.id)}` : "No slots yet"}</footer></article>`;
}
function filter() {
  const found = offers.filter(
    (o) =>
      o.mentor !== me.username &&
      [o.mentor, o.skill, o.category]
        .join(" ")
        .toLowerCase()
        .includes($("#q").value.toLowerCase()) &&
      (!$("#cat").value || o.category === $("#cat").value) &&
      o.rating >= Number($("#rating").value) &&
      (!$("#day").value ||
        o.slots.some(
          (s) =>
            new Date(s.start).toLocaleDateString("sv-SE", {
              timeZone: "Asia/Kolkata",
            }) === $("#day").value,
        )),
  );
  $("#count").textContent =
    found.length + " " + (found.length === 1 ? "skill" : "skills");
  $("#results").innerHTML =
    found.map((o) => card(o)).join("") ||
    empty("No matches. Try another skill or date.");
}
function session(b) {
  const own = b.mentor === me.username,
    future = Date.parse(b.start) > Date.now(),
    ended = Date.parse(b.end) <= Date.now();
  let buttons = "";
  if (b.status === "pending" && own)
    buttons =
      (future ? btn("Accept", "accept", b.id) : "") +
      btn("Reject", "reject", b.id, "light");
  else if (b.status === "pending" || (b.status === "accepted" && future))
    buttons = btn("Cancel", "cancel", b.id, "light");
  if (b.status === "accepted" && ended)
    buttons = b.confirmed
      ? "Waiting for the other participant"
      : btn("Confirm completion", "confirm", b.id);
  if (b.status === "completed" && !own && !b.reviewed)
    buttons = btn("Rate mentor", "rate", b.id);
  return `<article><small>${own ? "Teaching" : "Learning"} · ${b.status}</small><h2>${esc(b.skill)}</h2><p>With @${esc(own ? b.learner : b.mentor)} · ${b.minutes} min<br>${date(b.start)}</p><p>${esc(b.note)}</p><footer>${buttons}</footer></article>`;
}
async function load() {
  try {
    [me, offers, sessions] = await Promise.all(
      ["profile", "offers", "sessions"].map((p) => api(p)),
    );
    page = location.hash.slice(1) || "Explore";
    document
      .querySelectorAll("nav a")
      .forEach((a) => a.classList.toggle("active", a.hash === "#" + page));
    const total = (teaching) =>
      sessions
        .filter(
          (b) =>
            b.status === "completed" && (b.mentor === me.username) === teaching,
        )
        .reduce((x, b) => x + b.minutes, 0);
    const mine = offers.filter((o) => o.mentor === me.username);
    const hero = (title, subtitle) =>
      `<section><div><small>Hi, ${esc(me.username)}.</small><h1>${title}</h1><span>${subtitle}</span></div><a href="#Wallet" class="balance"><small>Time credit</small><strong>${me.available} <i>min</i></strong><span>${me.reserved} reserved</span></a></section>`;
    if (page === "Teaching")
      app.innerHTML =
        hero("Share a skill", "Earn one credit for every minute you teach.") +
        `<h2>My offers ${btn("+ Add skill", "new", 0)}</h2><div class="grid">${mine.map((o) => card(o, true)).join("") || empty("Add a skill, then publish your first time slot.")}</div>`;
    else if (page === "Sessions")
      app.innerHTML =
        hero(
          "My sessions",
          "Confirm together after class to transfer credits.",
        ) +
        `<div class="grid">${sessions.map(session).join("") || empty("Your requests will appear here.")}</div>`;
    else if (page === "Wallet")
      app.innerHTML =
        hero(
          "My wallet",
          total(true) +
            " minutes taught · " +
            total(false) +
            " minutes learned",
        ) +
        `<article><h2>Available credit history</h2>${me.history.map((h) => `<div class="line"><span>${h.kind} ${h.booking_id ? "#" + h.booking_id : ""}<br><small>${date(h.created)}</small></span><b>${h.change > 0 ? "+" : ""}${h.change}</b></div>`).join("")}</article>`;
    else if (page === "Profile")
      app.innerHTML =
        hero(
          "My profile",
          "Your bio and college appear on your teaching offers.",
        ) +
        `<article><h2>@${esc(me.username)}</h2><p>${esc(me.college)}</p><p>${esc(me.bio)}</p>${btn("Edit profile", "profile", 0)}</article>`;
    else {
      app.innerHTML =
        hero(
          "Learn from <em>each other.</em>",
          "Spend a minute learning. Earn it back by teaching someone else.",
        ) +
        `<div class="filters"><input type="search" id="q" aria-label="Search" placeholder="Search by skill or mentor"><select id="cat" aria-label="Category"><option value="">All categories</option>${options([...new Set(offers.map((o) => o.category))])}</select><select id="rating" aria-label="Rating"><option value="0">Any rating</option><option value="4">4 stars and up</option><option value="5">5 stars</option></select><input type="date" id="day" aria-label="Available on date in India"></div><div class="caption"><b>Available lessons</b><span id="count"></span></div><div class="grid" id="results"></div>`;
      $(".filters").oninput = filter;
      filter();
    }
  } catch (e) {
    toast(e.message);
  }
}
app.onclick = (e) => {
  const { act, id } = e.target.dataset;
  if (!act) return;
  const o = offers.find((x) => x.id == id) || {};
  if (["edit", "new"].includes(act)) {
    dialog(
      "Teaching offer",
      input("Skill", "skill", o.skill) +
        input("Category", "category", o.category, "text", 40) +
        `<label>Level<select name="level">${options(["Beginner", "Intermediate", "Advanced"])}</select></label>` +
        input(
          "What will you teach?",
          "description",
          o.description,
          "text",
          240,
        ),
      "Save offer",
      (d) => api(o.id ? "offers/" + id : "offers", o.id ? "PATCH" : "POST", d),
    );
    modal.querySelector("select").value = o.level || "Beginner";
  } else if (act === "profile")
    dialog(
      "Edit profile",
      `<label>College<input name="college" maxlength="100" value="${esc(me.college)}"></label><label>Bio<textarea name="bio" maxlength="300">${esc(me.bio)}</textarea></label>`,
      "Save",
      (d) => api("profile", "PATCH", d),
    );
  else if (act === "publish")
    dialog(
      "Publish a slot",
      input("Start time in India (IST)", "start", "", "datetime-local") +
        '<label>Minutes<select name="minutes">' +
        options([15, 30, 45, 60]) +
        "</select></label>",
      "Publish",
      (d) =>
        api("slots", "POST", { ...d, offer: id, start: d.start + ":00+05:30" }),
    );
  else if (act === "book")
    dialog(
      esc(o.skill),
      `<label>Choose a slot<select name="slot">${o.slots.map((s) => `<option value="${s.id}">${date(s.start)} · ${s.minutes} credits</option>`).join("")}</select></label><p>Credits are held until completion or cancellation.</p>`,
      "Request session",
      (d) => api("sessions", "POST", d),
    );
  else if (act === "rate")
    dialog(
      "Rate your mentor",
      '<label>Stars<select name="rating">' +
        options([5, 4, 3, 2, 1]) +
        '</select></label><label>Public review<textarea name="comment" maxlength="300"></textarea></label>',
      "Submit",
      (d) => api("reviews", "POST", { ...d, booking: id }),
    );
  else if (["archive", "remove"].includes(act))
    dialog(
      "Remove this " + (act === "archive" ? "offer" : "slot") + "?",
      "",
      "Remove",
      () => api((act === "archive" ? "offers/" : "slots/") + id, "DELETE"),
    );
  else
    dialog(
      e.target.textContent + "?",
      act === "accept"
        ? input("Meeting link or location", "note", "", "text", 200)
        : "",
      "Continue",
      (d) => api("sessions/" + id, "POST", { action: act, ...d }),
    );
};
window.onhashchange = load;
load();
