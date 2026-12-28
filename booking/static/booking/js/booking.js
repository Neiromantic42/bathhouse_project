(() => {
    "use strict";
    const C = JSON.parse(document.getElementById("bk-config").textContent);
    const $ = (id) => document.getElementById(id);
    const form = $("bk-form"), el = form.elements;
    const pad = (n) => String(n).padStart(2, "0");
    const iso = (y, m, d) => `${y}-${pad(m + 1)}-${pad(d)}`;
    const hhmm = (h) => `${pad(Math.floor(h))}:${pad(Math.round((h % 1) * 60))}`;
    const hours = (s) => {
        const [h, m] = s.split(":").map(Number);
        return h + m / 60;
    };
    const money = (n) => n.toLocaleString("ru-RU") + " ₽";

    // «Сегодня» и текущий час по времени бани, а не устройства гостя
    function now() {
        const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", {
            timeZone: C.timeZone, year: "numeric", month: "2-digit", day: "2-digit",
            hour: "2-digit", minute: "2-digit", hourCycle: "h23",
        }).formatToParts(new Date()).map((x) => [x.type, x.value]));
        return {date: `${p.year}-${p.month}-${p.day}`, hour: +p.hour + p.minute / 60};
    }

    let [year, month] = now().date.split("-").map(Number);
    month -= 1;
    let day = null, start = null, request = 0;
    const unavailable = new Set();

    // Демо и API возвращают один формат: {available, busy:[{start,end}]}
    async function loadAvailability(date) {
        if (C.demo) {
            await new Promise((r) => setTimeout(r, 300));
            const d = +date.slice(-2);
            return {
                available: d % 11 !== 0,
                busy: d % 3 === 0 ? [{start: "14:00", end: "17:00"}] : [],
            };
        }
        const res = await fetch(`${C.apiUrl}?date=${encodeURIComponent(date)}`, {
            headers: {Accept: "application/json"},
        });
        if (!res.ok) throw new Error(res.status);
        const data = await res.json();
        if (typeof data.available !== "boolean" || !Array.isArray(data.busy)) throw new Error("format");
        return data;
    }

    const shift = (date, k) =>
        new Date(Date.parse(date + "T12:00:00Z") + k * 864e5).toISOString().slice(0, 10);

    // Визит может перейти через полночь, поэтому смотрим и соседние дни.
    // Часы считаются от 00:00 выбранной даты.
    async function loadAround(date) {
        const days = await Promise.all([-1, 0, 1].map((k) => loadAvailability(shift(date, k))));
        const busy = days.flatMap((data, i) => data.busy.map((b) => {
            const from = hours(b.start);
            let to = hours(b.end);
            if (to <= from) to += 24;
            return {from: from + (i - 1) * 24, to: to + (i - 1) * 24};
        }));
        // Следующий день закрыт: визит должен закончиться до полуночи
        if (!days[2].available) busy.push({from: 24 + C.buffer, to: 48});
        return {available: days[1].available, busy};
    }

    function freeStarts(data, date, duration) {
        const t = now(), result = [];
        if (!data.available) return result;

        // Определяем сезон по выбранной дате
        const md = date.slice(5);
        const preparation = md >= "04-15" && md <= "10-15"
            ? C.summerPreparation
            : C.winterPreparation;

        // Минимально допустимое время начала бронирования
        const dayNumber = (d) => Date.parse(d + "T00:00:00Z") / 864e5;
        const earliest = dayNumber(t.date) * 24 + t.hour + preparation;
        const selectedDay = dayNumber(date);

        for (let s = 0; s < 24; s++) {
            if (selectedDay * 24 + s < earliest) continue;

            const clash = data.busy.some((b) =>
                s < b.to + C.buffer && s + duration + C.buffer > b.from);
            if (!clash) result.push(s);
        }
        return result;
    }

    function calendar() {
        const today = now().date;
        $("bk-month").textContent = new Date(year, month).toLocaleString("ru-RU", {month: "long", year: "numeric"});
        $("bk-prev").disabled = iso(year, month, 1) <= today;
        const box = $("bk-days");
        box.replaceChildren();
        for (let i = (new Date(year, month, 1).getDay() + 6) % 7; i > 0; i--) box.append(document.createElement("span"));
        for (let d = 1; d <= new Date(year, month + 1, 0).getDate(); d++) {
            const date = iso(year, month, d), b = document.createElement("button");
            b.type = "button";
            b.textContent = d;
            b.disabled = date < today;
            b.classList.toggle("today", date === today);
            b.classList.toggle("unavailable", unavailable.has(date));
            b.setAttribute("aria-label", date + (unavailable.has(date) ? ", недоступно" : ""));
            b.setAttribute("aria-pressed", date === day);
            b.onclick = () => {
                day = el.date.value = date;
                $("bk-date-field").textContent = date.split("-").reverse().join(".");
                showCalendar(false);
                calendar();
                times();
            };
            box.append(b);
        }
    }

    const timeSelect = $("bk-time");

    function showCalendar(open) {
        $("bk-cal").hidden = !open;
        $("bk-date-field").setAttribute("aria-expanded", open);
    }

    async function times() {
        if (!day) return;
        const id = ++request, date = day, duration = +el.duration.value;
        const status = $("bk-status"), previous = start;
        start = null;
        timeSelect.disabled = true;
        timeSelect.replaceChildren(new Option("Загрузка…", ""));
        $("bk-retry").hidden = true;
        status.textContent = "";
        price();
        try {
            const data = await loadAround(date);
            if (id !== request) return; // пришёл устаревший ответ
            if (!data.available) unavailable.add(date); else unavailable.delete(date);
            calendar();
            const free = freeStarts(data, date, duration);
            timeSelect.replaceChildren(new Option(free.length ? "Выберите время" : "Нет времени", ""));
            free.forEach((s) => timeSelect.add(new Option(hhmm(s), s)));
            timeSelect.disabled = !free.length;
            if (free.includes(previous)) {
                start = previous;
                timeSelect.value = previous;
            }
            status.textContent = !data.available ? "Эта дата недоступна. Выберите другую."
                : free.length ? "" : "Свободного времени нет. Измените дату или продолжительность.";
            price();
        } catch {
            if (id !== request) return;
            timeSelect.replaceChildren(new Option("Ошибка", ""));
            status.textContent = "Не удалось загрузить свободное время.";
            $("bk-retry").hidden = false;
        }
    }

    function price() {
        if (!day) return;
        const n = +el.duration.value;
        const weekend = [0, 6].includes(new Date(day + "T12:00:00Z").getUTCDay()) || C.holidays.includes(day.slice(5)) || C.holidays.includes(day);
        const rate = weekend ? C.weekendPrice : C.weekdayPrice;
        const free = !weekend && n >= 3 ? 1 : 0;
        let sum = (n - free) * rate;
        let extras = "";
        ["brooms", "teas"].forEach((key) => {
            const select = form.querySelector(`[data-extra="${key}"]`);
            const item = C[key].find((x) => x.id === select.value);
            if (item) {
                sum += item.price;
                extras += `. ${item.name}: ${money(item.price)}`;
            }
        });
        $("bk-sum").textContent = money(sum);
        $("bk-detail").textContent = `${weekend ? "Выходной или праздник" : "Будний день"}: ${money(rate)} за час` +
            (free ? ", третий час бесплатно" : "") + (start === null ? "" : `. С ${hhmm(start)} до ${hhmm((start + n) % 24)}${start + n > 24 ? " следующего дня" : ""}`) + extras;
    }

    for (let h = C.minHours; h <= C.maxHours; h++) el.duration.add(new Option(`${h} ч`, h));
    for (let g = 1; g <= C.maxGuests; g++) el.guests.add(new Option(g, g));
    form.querySelectorAll("[data-extra]").forEach((s) =>
        C[s.dataset.extra].forEach((x) => s.add(new Option(`${x.name}, ${money(x.price)}`, x.id))));
    el.duration.onchange = times;
    timeSelect.onchange = () => {
        start = timeSelect.value ? +timeSelect.value : null;
        price();
    };
    $("bk-date-field").onclick = () => showCalendar($("bk-cal").hidden);
    document.addEventListener("click", (e) => {
        if (!e.target.closest(".bk-date")) showCalendar(false);
    });
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && !$("bk-cal").hidden) {
            showCalendar(false);
            $("bk-date-field").focus();
        }
    });
    form.addEventListener("change", (e) => {
        if (e.target.dataset.extra) price();
    });
    $("bk-retry").onclick = times;
    $("bk-prev").onclick = () => {
        if (--month < 0) {
            month = 11;
            year--;
        }
        calendar();
    };
    $("bk-next").onclick = () => {
        if (++month > 11) {
            month = 0;
            year++;
        }
        calendar();
    };

    form.onsubmit = (e) => {
        e.preventDefault();
        const digits = el.phone.value.replace(/\D/g, "").length;
        const error = !day ? "Выберите дату." : start === null ? "Выберите время начала."
            : !el.name.value.trim() ? "Укажите имя."
                : digits < 10 || digits > 15 ? "Проверьте номер телефона."
                    : !el.email.value.trim() || !el.email.validity.valid ? "Укажите корректный email: на него придёт уведомление." : "";
        const message = $("bk-message"), button = form.querySelector(".bk-submit");
        message.textContent = error;
        if (error) return;
        button.disabled = true;
        message.textContent = "Отправляем заявку…";
        fetch(location.pathname, {method: "POST", body: new FormData(form)})
            .then((res) => res.json())
            .then((data) => {
                message.textContent = data.message;
                start = null;
                times(); // обновить занятое время
            })
            .catch(() => {
                message.textContent = "Нет ответа от сервера. Прежде чем отправлять повторно, свяжитесь с администратором.";
            })
            .finally(() => {
                button.disabled = false;
            });
    };
    calendar();
})();