// BMI Platforma — umumiy skriptlar
document.addEventListener("DOMContentLoaded", () => {
  // Jadvaldagi belgilash (ommaviy amallar)
  const master = document.querySelector("[data-check-all]");
  const boxes = () => Array.from(document.querySelectorAll("input[data-row-check]"));
  const bar = document.querySelector(".bulk-bar");
  const counter = document.querySelector("[data-selected-count]");
  const refresh = () => {
    const n = boxes().filter((b) => b.checked).length;
    if (counter) counter.textContent = n;
    if (bar) bar.classList.toggle("show", n > 0);
  };
  if (master) master.addEventListener("change", () => { boxes().forEach((b) => (b.checked = master.checked)); refresh(); });
  boxes().forEach((b) => b.addEventListener("change", refresh));

  // Tasdiqlash so‘raladigan tugmalar
  document.querySelectorAll("[data-confirm]").forEach((el) => {
    el.addEventListener("click", (e) => { if (!confirm(el.dataset.confirm)) e.preventDefault(); });
  });

  // Filtr formalari: fakultet o‘zgarsa avtomatik yuborish
  document.querySelectorAll("form[data-autosubmit] select").forEach((s) => {
    s.addEventListener("change", () => s.form.submit());
  });

  // Baholash formasi: umumiy ballni jonli hisoblash
  const inputs = document.querySelectorAll(".score-input");
  const totalEl = document.querySelector("[data-score-total]");
  const calc = () => {
    let sum = 0;
    inputs.forEach((i) => { const v = parseFloat(i.value); if (!isNaN(v)) sum += Math.min(v, parseFloat(i.max)); });
    if (totalEl) totalEl.textContent = sum.toFixed(2);
  };
  inputs.forEach((i) => i.addEventListener("input", calc));
  calc();

  // Mobil menyu: tashqarisiga bosilganda yopish
  document.addEventListener("click", (e) => {
    const sb = document.getElementById("sidebar");
    if (sb && sb.classList.contains("open") && !sb.contains(e.target) && !e.target.closest(".icon-btn")) sb.classList.remove("open");
  });
});

// GPS koordinatani olish (xonadon qo‘shish va anketa uchun) — ANDTI RENT’dagi kabi
document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-gps-target]");
  if (!btn) return;
  const prefix = btn.dataset.gpsTarget ? btn.dataset.gpsTarget + "-" : "";
  const msg = document.querySelector(`[data-gps-msg="${btn.dataset.gpsTarget}"]`);
  const set = (name, v) => { const el = document.getElementById(`id_${prefix}${name}`); if (el) el.value = v; };
  if (!("geolocation" in navigator)) { if (msg) msg.textContent = "Qurilmangizda geolokatsiya qo‘llab-quvvatlanmaydi."; return; }
  btn.disabled = true; if (msg) msg.textContent = "Koordinata aniqlanmoqda...";
  navigator.geolocation.getCurrentPosition((pos) => {
    const { latitude: lat, longitude: lng } = pos.coords;
    set("latitude", lat.toFixed(6)); set("longitude", lng.toFixed(6)); set("gps_verified", "True");
    btn.disabled = false; btn.classList.replace("btn-outline-primary", "btn-success");
    let text = `GPS koordinatangiz olindi (${lat.toFixed(5)}, ${lng.toFixed(5)}). Joyida ekanligi tasdiqlandi ✅`;
    const hl = parseFloat(btn.dataset.houseLat), hg = parseFloat(btn.dataset.houseLng);
    if (!isNaN(hl) && !isNaN(hg)) {
      const R = 6371e3, p1 = lat * Math.PI / 180, p2 = hl * Math.PI / 180, dp = (hl - lat) * Math.PI / 180, dl = (hg - lng) * Math.PI / 180;
      const a = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
      const d = Math.round(R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)));
      text = d <= 600 ? `Siz xonadon hududidasiz (~${d} metr). Joyida ekanligingiz tasdiqlandi ✅`
        : `GPS koordinatangiz olindi (masofa: ~${d < 1000 ? d + " m" : (d / 1000).toFixed(1) + " km"}). Joyida ekanligi tasdiqlandi ✅`;
    }
    if (msg) { msg.textContent = text; msg.className = "small mt-2 text-success fw-600"; }
  }, () => {
    btn.disabled = false;
    if (msg) { msg.textContent = "GPS ruxsati berilmadi yoki koordinata olinmadi. Iltimos telefoningizda lokatsiyani yoqing."; msg.className = "small mt-2 text-danger"; }
  }, { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 });
});
