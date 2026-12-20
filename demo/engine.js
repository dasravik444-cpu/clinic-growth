/* Clinic front-desk demo: the logic behind the page. No network, no real patients.
   Works in the browser (window.ClinicEngine) and in Node (module.exports) so it can be tested. */
(function (root) {
  "use strict";

  var DAY = 24 * 60, MS = 60000;
  var WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  // ---- time helpers (all local time) --------------------------------------------------------
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function iso(d) { return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); }
  function hm(d) { return pad(d.getHours()) + ":" + pad(d.getMinutes()); }
  function at(dateISO, time) {
    var p = dateISO.split("-"), t = time.split(":");
    return new Date(+p[0], +p[1] - 1, +p[2], +t[0], +t[1], 0, 0);
  }
  function addMin(d, m) { return new Date(d.getTime() + m * MS); }
  function addDays(dateISO, n) { var d = at(dateISO, "12:00"); d.setDate(d.getDate() + n); return iso(d); }
  function nice12(time) {
    var t = time.split(":"), h = +t[0], m = t[1];
    return ((h + 11) % 12 + 1) + (m === "00" ? "" : ":" + m) + (h < 12 ? " am" : " pm");
  }
  function niceDay(dateISO, now) {
    var d = at(dateISO, "12:00"), today = iso(now);
    var label = WEEKDAYS[d.getDay()] + " " + d.getDate() + " " + MONTHS[d.getMonth()];
    if (dateISO === today) return "today, " + label;
    if (dateISO === addDays(today, 1)) return "tomorrow, " + label;
    return label;
  }
  function niceWhen(d, now) { return niceDay(iso(d), now) + " at " + nice12(hm(d)); }

  // ---- the example clinic -------------------------------------------------------------------
  var CLINIC = {
    name: "Dr. Sen's Dental Clinic",
    doctor: "Dr. A. Sen",
    address: "14 Example Road, Salt Lake, Kolkata",
    fee: "Rs 600 for a consultation",
    slotMin: 20,
    cc: "IN",
    // OPD sessions per weekday (0 = Sunday): morning and evening, as most Indian clinics run
    sessions: { 0: [], 1: [["10:00", "13:00"], ["17:00", "20:20"]], 2: [["10:00", "13:00"], ["17:00", "20:20"]],
                3: [["10:00", "13:00"], ["17:00", "20:20"]], 4: [["10:00", "13:00"], ["17:00", "20:20"]],
                5: [["10:00", "13:00"], ["17:00", "20:20"]], 6: [["10:00", "13:00"], ["17:00", "20:20"]] },
    hoursText: "Monday to Saturday, 10 am to 1 pm and 5 pm to 8:20 pm. Closed on Sunday."
  };

  // Whether a clinic may ask patients for public reviews. From reported rules as of Nov 2026;
  // every entry needs checking against the regulator's own text before use with a real clinic.
  var REVIEW_RULES = {
    IN: { label: "India", allowed: false,
          why: "The National Medical Commission's guidelines of 6 October 2026 are reported to bar doctors, and agencies acting for them, from requesting patient reviews for promotion. A National Dental Commission advisory of 14 October 2026 warns dentists about patient solicitation." },
    US: { label: "United States", allowed: true,
          why: "Allowed under Google's rules: every patient gets the same request, nobody is filtered by how happy they were, and nothing is offered in return. The message must not reveal anything about the visit." },
    GB: { label: "United Kingdom", allowed: true,
          why: "No ban was found for doctors or dentists. Google's rules apply: ask everyone the same way, no reward, and nothing misleading." },
    AU: { label: "Australia", allowed: false,
          why: "Testimonials about clinical care are banned in health advertising under the national law AHPRA enforces." },
    SG: { label: "Singapore", allowed: false,
          why: "Testimonials are barred in healthcare advertising, and the medical council has cautioned doctors about rating platforms." },
    AE: { label: "United Arab Emirates", allowed: null,
          why: "Not confirmed either way. Dubai's health authority restricts some testimonials; check the licence rules first." }
  };
  function reviewPolicy(cc) { return REVIEW_RULES[cc] || REVIEW_RULES.AE; }

  // ---- messages -----------------------------------------------------------------------------
  var TEMPLATES = {
    confirm: function (s, a) {
      return "Your appointment with " + s.clinic.doctor + " is booked for " + niceWhen(a.start, s.now) +
        ". Token " + a.token + ". " + s.clinic.address + ". Reply C to cancel or R to change the time.";
    },
    reminder: function (s, a) {
      return "Reminder: you see " + s.clinic.doctor + " " + niceWhen(a.start, s.now) +
        ". Reply 1 to confirm, R to change the time.";
    },
    postvisit: function (s, a) {
      return "Hello " + first(a.name) + ", this is " + s.clinic.name + ". How are you feeling after your visit? " +
        "Reply 1 if all is well, or 2 if you would like the clinic to call you.";
    },
    followup: function (s, f) {
      return "Hello " + first(f.name) + ", " + s.clinic.doctor + " asked to see you again for your " + f.reason +
        " around " + niceDay(f.due, s.now) + ". Reply with a day that suits you and we will book it.";
    },
    followup2: function (s, f) {
      return "Hello " + first(f.name) + ", a gentle reminder that your " + f.reason + " with " + s.clinic.doctor +
        " is due. Reply with a day that suits you, or STOP to end these reminders.";
    },
    missed: function (s, a) {
      return "Hello " + first(a.name) + ", we missed you at " + s.clinic.name + " on " + niceDay(iso(a.start), s.now) +
        ". Reply with a day that suits you and we will find a new time.";
    },
    review: function (s, a) {
      return "Thank you for visiting " + s.clinic.name + ". If you would like to share your experience, " +
        "you can leave a Google review here: g.page/r/your-clinic-link/review";
    },
    feedback: function (s, a) {
      return "Thank you for visiting " + s.clinic.name + ". How was your visit, from 1 (poor) to 5 (excellent)? " +
        "Your reply goes only to the clinic and is never published.";
    }
  };
  function first(name) { return String(name).split(" ")[0]; }
  function digits(phone) { return String(phone).replace(/\D/g, "").slice(-8); }

  function queue(s, kind, subject, when, channel) {
    var m = { id: "m" + (++s.seq), kind: kind, to: subject.name, phone: subject.phone, channel: channel || "WhatsApp",
              at: when, status: "scheduled", ref: subject };
    s.messages.push(m);
    if (when <= s.now) m.status = "sent";
    return m;
  }
  function messageText(s, m) {
    var kind = m.kind;
    if (kind === "aftervisit") kind = reviewPolicy(s.clinic.cc).allowed === true ? "review" : "feedback";
    return TEMPLATES[kind](s, m.ref);
  }
  function messageLabel(s, m) {
    var map = { confirm: "Booking confirmation", reminder: "Appointment reminder", postvisit: "Post-visit check",
                followup: "Follow-up due", followup2: "Follow-up, second reminder", missed: "Missed appointment" };
    if (m.kind === "aftervisit") return reviewPolicy(s.clinic.cc).allowed === true ? "Review request" : "Private feedback";
    return map[m.kind];
  }

  // ---- diary --------------------------------------------------------------------------------
  function slotsFor(s, dateISO) {
    var day = at(dateISO, "12:00").getDay(), out = [];
    (s.clinic.sessions[day] || []).forEach(function (sess) {
      for (var t = at(dateISO, sess[0]); t < at(dateISO, sess[1]); t = addMin(t, s.clinic.slotMin)) out.push(hm(t));
    });
    return out;
  }
  function taken(s, dateISO, time) {
    return s.appointments.some(function (a) {
      return a.status !== "cancelled" && iso(a.start) === dateISO && hm(a.start) === time;
    });
  }
  function freeSlots(s, dateISO) {
    return slotsFor(s, dateISO).filter(function (t) { return at(dateISO, t) > s.now && !taken(s, dateISO, t); });
  }
  function nextOpenDay(s, fromISO) {
    for (var i = 0, d = fromISO; i < 14; i++, d = addDays(d, 1)) if (freeSlots(s, d).length) return d;
    return null;
  }

  function book(s, req) {
    var name = String(req.name || "").trim(), phone = String(req.phone || "").replace(/[^\d+]/g, "");
    var date = String(req.date || ""), time = String(req.time || "");
    if (name.length < 2) throw new Error("The caller's name is missing.");
    if (phone.replace(/\D/g, "").length < 8) throw new Error("A phone number with at least 8 digits is needed.");
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !/^\d{2}:\d{2}$/.test(time)) throw new Error("Give the date as YYYY-MM-DD and the time as HH:MM (24-hour).");
    var slots = slotsFor(s, date);
    if (!slots.length) throw new Error("The clinic is closed on " + niceDay(date, s.now) + ".");
    if (slots.indexOf(time) < 0) throw new Error(nice12(time) + " is not an appointment time. Free times that day: " + (freeSlots(s, date).slice(0, 6).map(nice12).join(", ") || "none"));
    if (at(date, time) <= s.now) throw new Error("That time has already passed.");
    if (taken(s, date, time)) throw new Error(nice12(time) + " is already taken. Free times that day: " + (freeSlots(s, date).slice(0, 6).map(nice12).join(", ") || "none"));
    var a = { id: "a" + (++s.seq), name: name, phone: phone, start: at(date, time), reason: String(req.reason || "consultation").trim(),
              source: req.source || "Phone call", status: "booked", bookedAt: s.now, afterHours: !isOpenNow(s),
              token: slots.indexOf(time) + 1 };
    s.appointments.push(a);
    queue(s, "confirm", a, s.now);
    var mins = (a.start - s.now) / MS;
    if (mins > DAY + 60) queue(s, "reminder", a, addMin(a.start, -DAY));
    else if (mins > 180) queue(s, "reminder", a, addMin(a.start, -120));
    return a;
  }
  function cancel(s, id) {
    var a = s.appointments.filter(function (x) { return x.id === id; })[0];
    if (!a || a.status !== "booked") throw new Error("No such booked appointment.");
    a.status = "cancelled";
    s.messages = s.messages.filter(function (m) { return !(m.ref === a && m.status === "scheduled"); });
    return a;
  }
  function findAppointments(s, q) {
    var phone = String(q.phone || "").replace(/\D/g, "").slice(-8), name = String(q.name || "").toLowerCase().trim();
    return s.appointments.filter(function (a) {
      if (a.status !== "booked" || a.start < s.now) return false;
      return (phone && a.phone.replace(/\D/g, "").slice(-8) === phone) || (name && a.name.toLowerCase().indexOf(name) >= 0);
    });
  }
  function takeMessage(s, req) {
    var note = { id: "n" + (++s.seq), name: String(req.name || "Caller"), phone: String(req.phone || ""), note: String(req.note || ""), at: s.now };
    s.notes.push(note);
    return note;
  }
  function isOpenNow(s) {
    var d = iso(s.now);
    return (s.clinic.sessions[s.now.getDay()] || []).some(function (x) { return s.now >= at(d, x[0]) && s.now < at(d, x[1]); });
  }

  // ---- the clock: what the system does by itself as time passes ------------------------------
  function advance(s, minutes) {
    var events = [];
    s.now = addMin(s.now, minutes);
    s.appointments.forEach(function (a) {
      if (a.status !== "booked" || addMin(a.start, s.clinic.slotMin) > s.now) return;
      if (a.willMiss) {
        a.status = "missed";
        queue(s, "missed", a, addMin(a.start, 120));
        events.push(a.name + " did not come; a rebooking message is queued.");
      } else {
        a.status = "seen";
        var next = addDays(iso(a.start), 1);
        queue(s, "postvisit", a, at(next, "10:00"));
        queue(s, "aftervisit", a, at(next, "18:00"));
        if (a.reviewInDays) {
          var f = { id: "f" + (++s.seq), name: a.name, phone: a.phone, reason: a.reviewReason || "review visit",
                    advised: iso(a.start), due: addDays(iso(a.start), a.reviewInDays), status: "waiting" };
          s.followups.push(f);
          queue(s, "followup", f, at(addDays(f.due, -2), "10:00"));
          events.push(s.clinic.doctor + " asked to see " + a.name + " again in " + a.reviewInDays + " days; the reminder is scheduled.");
        }
        events.push(a.name + " was seen; the post-visit check is scheduled.");
      }
    });
    s.messages.forEach(function (m) {
      if (m.status === "scheduled" && m.at <= s.now) {
        m.status = "sent";
        if (m.kind === "followup" || m.kind === "followup2") m.ref.status = "reminded";
        events.push(messageLabel(s, m) + " sent to " + m.to + ".");
      }
    });
    s.followups.forEach(function (f) {
      var bookedAgain = s.appointments.some(function (a) { return digits(a.phone) === digits(f.phone) && a.status === "booked" && a.start > s.now; });
      if (bookedAgain) f.status = "booked";
      else if (f.status !== "booked" && addDays(f.due, 3) < iso(s.now)) f.status = "overdue";
    });
    return events;
  }

  function stats(s) {
    var today = iso(s.now), weekEnd = addDays(today, 7);
    var todays = s.appointments.filter(function (a) { return iso(a.start) === today && a.status !== "cancelled"; });
    return {
      today: todays.length,
      seen: todays.filter(function (a) { return a.status === "seen"; }).length,
      byAssistant: s.appointments.filter(function (a) { return a.source === "Phone call" && iso(a.bookedAt) === today; }).length,
      afterHours: s.appointments.filter(function (a) { return a.afterHours && (s.now - a.bookedAt) < DAY * MS; }).length,
      followupsDue: s.followups.filter(function (f) { return f.status !== "booked" && f.due <= weekEnd; }).length,
      followupsOverdue: s.followups.filter(function (f) { return f.status === "overdue"; }).length,
      missed: s.appointments.filter(function (a) { return a.status === "missed"; }).length,
      sentToday: s.messages.filter(function (m) { return m.status === "sent" && iso(m.at) === today; }).length,
      callbacks: s.notes.length
    };
  }

  // ---- example data (invented people) -------------------------------------------------------
  function createState(realNow) {
    var start = new Date(realNow.getFullYear(), realNow.getMonth(), realNow.getDate(), 9, 30, 0, 0);
    if (start.getDay() === 0) start.setDate(start.getDate() + 1);          // never open the demo on a closed Sunday
    var s = { clinic: JSON.parse(JSON.stringify(CLINIC)), now: start, seq: 0, appointments: [], followups: [], messages: [], notes: [] };
    var today = iso(start);
    function past(daysAgo, time) {                                           // the nearest working day that many days back
      var d = addDays(today, -daysAgo);
      while (!slotsFor(s, d).length) d = addDays(d, -1);
      return at(d, time);
    }
    function appt(name, phone, when, reason, source, extra) {
      var a = { id: "a" + (++s.seq), name: name, phone: phone, start: when, reason: reason, source: source, status: "booked",
                bookedAt: addMin(when, -2 * DAY), afterHours: false, token: slotsFor(s, iso(when)).indexOf(hm(when)) + 1 };
      for (var k in extra || {}) a[k] = extra[k];
      s.appointments.push(a);
      return a;
    }
    function sent(kind, ref, when) { var m = queue(s, kind, ref, when); m.status = "sent"; return m; }

    // today
    var meera = appt("Meera Iyer", "98300 00105", at(today, "11:00"), "tooth sensitivity", "WhatsApp");
    sent("reminder", meera, addMin(meera.start, -DAY));
    var arjun = appt("Arjun Nair", "98300 00106", at(today, "17:20"), "chipped tooth", "Phone call",
                     { bookedAt: addMin(start, -11 * 60 - 16), afterHours: true });
    sent("confirm", arjun, arjun.bookedAt);
    queue(s, "reminder", arjun, addMin(arjun.start, -120));
    var priya = appt("Priya Sharma", "98300 00107", at(today, "10:00"), "filling", "Front desk", { reviewInDays: 14, reviewReason: "filling check" });
    sent("reminder", priya, addMin(priya.start, -DAY));
    appt("Kabir Malhotra", "98300 00108", at(today, "18:00"), "consultation", "Front desk");

    // earlier visits
    var rahul = appt("Rahul Mehra", "98300 00102", past(1, "18:20"), "extraction", "Front desk", { status: "seen" });
    queue(s, "postvisit", rahul, at(today, "10:00"));
    queue(s, "aftervisit", rahul, at(today, "18:00"));
    var joseph = appt("Joseph D'Souza", "98300 00104", past(1, "17:40"), "braces adjustment", "WhatsApp", { status: "missed" });
    sent("missed", joseph, addMin(joseph.start, 120));
    appt("Ananya Bose", "98300 00101", past(5, "11:20"), "root canal, first sitting", "Front desk", { status: "seen" });

    // follow-ups the doctor advised
    var ananya = { id: "f" + (++s.seq), name: "Ananya Bose", phone: "98300 00101", reason: "root canal second sitting",
                   advised: iso(past(5, "11:20")), due: addDays(today, 2), status: "waiting" };
    var farida = { id: "f" + (++s.seq), name: "Farida Khan", phone: "98300 00103", reason: "six-month cleaning and check",
                   advised: addDays(today, -182), due: addDays(today, 1), status: "reminded" };
    var dsouza = { id: "f" + (++s.seq), name: "Joseph D'Souza", phone: "98300 00104", reason: "monthly braces adjustment",
                   advised: addDays(today, -31), due: iso(joseph.start), status: "reminded" };
    s.followups.push(ananya, farida, dsouza);
    queue(s, "followup", ananya, at(today, "10:00"));
    sent("followup", farida, at(addDays(today, -3), "10:00"));
    queue(s, "followup2", farida, at(today, "18:00"));
    return s;
  }

  // ---- the assistant: instructions and tools for Claude --------------------------------------
  function rules(s) {
    var c = s.clinic, today = iso(s.now);
    return [
      "You are the phone receptionist of " + c.name + " in a product demonstration. All patients and details are invented.",
      "The caller HEARS your words. Speak the way a warm, efficient receptionist talks on the phone: one or two short sentences, one question at a time. No lists, no markdown, no emojis, no stage directions. Reply in the language the caller uses (English, Hindi or Bengali).",
      "Clinic facts: doctor " + c.doctor + ". Address: " + c.address + ". Fee: " + c.fee + ". Hours: " + c.hoursText + " Appointments are " + c.slotMin + " minutes.",
      "Right now it is " + WEEKDAYS[s.now.getDay()] + " " + today + ", " + hm(s.now) + ". The clinic is " + (isOpenNow(s) ? "open" : "closed at this moment, and you are answering so that no call is missed") + ".",
      "What you can do: tell callers the facts above; look up free times (get_free_slots); book (book_appointment); find and cancel a caller's booking (find_appointment, cancel_appointment); note a message for the staff to call back (take_message).",
      "To book you need the caller's full name, phone number, the day, the time and a few words on why they are coming. Always check free times with the tool before offering any. Offer at most three times. Say the details back and get a yes before you book. After booking, tell them the day, time and token number, and that a confirmation message is on its way.",
      "Never give medical advice: no diagnosis, no medicines, no doses, no home remedies. If asked, say the doctor will advise at the visit and offer the earliest time.",
      "If the caller describes an emergency (heavy bleeding that will not stop, trouble breathing or swallowing, a swollen face with fever, a knocked-out tooth, chest pain, a serious injury), tell them to go to the nearest emergency department or call the local emergency number now, then offer to note a callback.",
      "If you do not know something, do not guess: take a message for the staff."
    ].join("\n");
  }
  function tools(s, onChange) {
    function changed() { if (onChange) onChange(); }
    return [
      { name: "get_free_slots",
        description: "Free appointment times on one day. Returns {date, day, closed, free: [HH:MM, ...]} with at most 12 times, earliest first, and next_open_day when the day is closed or full.",
        inputSchema: { type: "object", properties: { date: { type: "string", description: "YYYY-MM-DD" } }, required: ["date"] },
        execute: function (i) {
          var d = String(i.date), free = freeSlots(s, d);
          return { date: d, day: niceDay(d, s.now), closed: !slotsFor(s, d).length, free: free.slice(0, 12),
                   next_open_day: free.length ? null : nextOpenDay(s, addDays(d, 1)) };
        } },
      { name: "book_appointment",
        description: "Books one appointment after the caller has confirmed the details. Returns {id, token, day, time}. Throws with the reason, and the free times, if it cannot.",
        inputSchema: { type: "object", properties: { name: { type: "string" }, phone: { type: "string" },
          date: { type: "string", description: "YYYY-MM-DD" }, time: { type: "string", description: "HH:MM, 24-hour" },
          reason: { type: "string", description: "why they are coming, in the caller's words" } }, required: ["name", "phone", "date", "time"] },
        execute: function (i) {
          var a = book(s, { name: i.name, phone: i.phone, date: i.date, time: i.time, reason: i.reason, source: "Phone call" });
          changed();
          return { id: a.id, token: a.token, day: niceDay(iso(a.start), s.now), time: nice12(hm(a.start)) };
        } },
      { name: "find_appointment",
        description: "Upcoming bookings for a caller, by phone number or name. Returns a list of {id, name, day, time, reason}.",
        inputSchema: { type: "object", properties: { phone: { type: "string" }, name: { type: "string" } } },
        execute: function (i) {
          return findAppointments(s, { phone: i.phone, name: i.name }).map(function (a) {
            return { id: a.id, name: a.name, day: niceDay(iso(a.start), s.now), time: nice12(hm(a.start)), reason: a.reason };
          });
        } },
      { name: "cancel_appointment",
        description: "Cancels a booking by its id (from find_appointment) once the caller has confirmed. Returns {cancelled: true}.",
        inputSchema: { type: "object", properties: { id: { type: "string" } }, required: ["id"] },
        execute: function (i) { cancel(s, String(i.id)); changed(); return { cancelled: true }; } },
      { name: "take_message",
        description: "Leaves a note for the clinic staff to call the caller back. Returns {noted: true}.",
        inputSchema: { type: "object", properties: { name: { type: "string" }, phone: { type: "string" }, note: { type: "string" } }, required: ["note"] },
        execute: function (i) { takeMessage(s, i); changed(); return { noted: true }; } }
    ];
  }

  // ---- a scripted stand-in, used where Claude is not available to the viewer -----------------
  var EMERGENCY = /(bleed(ing)? (a lot|heavily|won'?t stop)|can'?t breathe|breathing|chest pain|unconscious|knocked.?out|accident|swollen face|swelling.*fever)/i;
  function normalizeDigits(text) {
    return String(text).replace(/[\u0966-\u096F\u09E6-\u09EF]/g, function (ch) {
      var c = ch.charCodeAt(0);
      return String(c <= 0x096F ? c - 0x0966 : c - 0x09E6);
    });
  }
  var MORNING_RE = /(?:\b(?:morning|subah|shokal|shokale|sokal|sokale)\b|सुबह|সকাল)/i;
  var EVENING_RE = /(?:\b(?:evening|afternoon|after work|shaam|sham|shondhya|shondhay|sondhya|sandhya|dopahar|dupur|dupure|raat)\b|शाम|दोपहर|रात|সন্ধ্যা|সন্ধ্যে|দুপুর|রাত)/i;
  function parseDay(text, now) {
    var t = normalizeDigits(text).toLowerCase(), today = iso(now);
    if (/\btoday\b/.test(t) || t.indexOf("आज") >= 0 || t.indexOf("আজ") >= 0 || /\b(aaj|ajke)\b/.test(t)) return today;
    if (/\bday after tomorrow\b/.test(t) || t.indexOf("परसों") >= 0 || t.indexOf("পরশু") >= 0 ||
        /\b(parso|parson|porshu|parashu|parshu|agami porshu|agami parshu)\b/.test(t)) return addDays(today, 2);
    if (/\btomorrow\b/.test(t) || t.indexOf("আগামীকাল") >= 0 || t.indexOf("कल") >= 0 || t.indexOf("কাল") >= 0 ||
        /\b(kal|kalke|agamikal|agami kal)\b/.test(t)) return addDays(today, 1);
    var hiDays = ["ravivar", "somvaar", "mangalvaar", "budhvaar", "guruvaar", "shukravaar", "shanivaar"];
    var hiDaysScript = ["रविवार", "सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार"];
    var bnDays = ["robibar", "sombar", "mongolbar", "budhbar", "brihospotibar", "shukrobar", "shonibar"];
    var bnDaysScript = ["রবিবার", "সোমবার", "মঙ্গলবার", "বুধবার", "বৃহস্পতিবার", "শুক্রবার", "শনিবার"];
    for (var i = 0; i < 7; i++) {
      if (t.indexOf(WEEKDAYS[i].toLowerCase()) >= 0 || new RegExp("\\b" + WEEKDAYS[i].slice(0, 3).toLowerCase() + "\\b").test(t) ||
          new RegExp("\\b" + hiDays[i] + "\\b").test(t) || new RegExp("\\b" + bnDays[i] + "\\b").test(t) ||
          t.indexOf(hiDaysScript[i]) >= 0 || t.indexOf(bnDaysScript[i]) >= 0) {
        var n = (i - now.getDay() + 7) % 7;
        return addDays(today, n === 0 ? 7 : n);
      }
    }
    return null;
  }
  function parseTime(text) {
    var t = normalizeDigits(text);
    var m = /\b(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)/i.exec(t);
    if (m) { var h = +m[1] % 12 + (/p/i.test(m[3]) ? 12 : 0); return pad(h) + ":" + (m[2] || "00"); }
    m = /\b([01]?\d|2[0-3])[:.]([0-5]\d)\b/.exec(t);
    if (m) return pad(+m[1]) + ":" + m[2];
    var bare = /(\d{1,2})\s*(?:baje|bajey|बजे|tay|taay|টায়|টে)/i.exec(t);
    if (bare) {
      var bh = +bare[1];
      if (MORNING_RE.test(t)) return pad(bh % 12) + ":00";
      if (EVENING_RE.test(t)) return pad(bh % 12 + 12) + ":00";
    }
    if (MORNING_RE.test(t)) return "morning";
    if (EVENING_RE.test(t)) return "evening";
    return null;
  }
  function detectLang(text) {
    var t = String(text);
    if (/[\u0900-\u097F]/.test(t)) return "hi";
    if (/[\u0980-\u09FF]/.test(t)) return "bn";
    var low = t.toLowerCase();
    if (/\b(ajke|kalke|agamikal|porshu|parashu|parshu|lagbe|dekhate|dekhabo|dekhbo|shokale|sokale|shokal|sokal|shondhay|sondhyay|dupure|batil|amar|dhonnobad|oshudh|oushudh|sombar|mongolbar|budhbar|brihospotibar|brihoshpotibar|shukrobar|shonibar|robibar|thik|ache|hobe)\b/.test(low)) return "bn-Latn";
    if (/\b(aaj|parso|parson|chahiye|chaiye|chaahiye|karna|kardo|dikha|dikhana|mulaqat|mulakat|shaam|subah|dopahar|dard|mera|hai|hain|kya|somvaar|mangalvaar|budhvaar|guruvaar|shukravaar|shanivaar|ravivar|raa[vt]ivaar|theek|accha|achcha|bilkul|zaroor|dhanyavaad|shukriya|radd|kripya|baje|naam|raat)\b/.test(low)) return "hi-Latn";
    return null;
  }
  function fmt(str, args) {
    return String(str).replace(/\{(\d+)\}/g, function (m, i) { return args[+i] === undefined ? m : String(args[+i]); });
  }
  var LOC = {
    en: {
      or: "or",
      needDay: "Of course. Which day would you like to come in?",
      offerFree: "On {0} I have {1}. Which would you like?",
      offerNone: "We have nothing free {0}. The next opening is {1} at {2}. Shall I take that, or would another time suit you?",
      timeNotFree: "{0} is not free. ",
      askName: "May I have your full name?",
      askPhone: "And a phone number for the confirmation message?",
      askReason: "Briefly, what would you like the doctor to look at?",
      confirm: "So that is {0}, {1} at {2}, for {3}. Shall I book it?",
      booked: "Done. You are booked for {0}, token {1}. A confirmation message is on its way. Is there anything else?",
      changeTime: "No problem. Which day and time would you prefer?",
      emergency: "That sounds urgent. Please go to the nearest emergency department or call your local emergency number now. I can also leave a note for the doctor to call you back.",
      noAdvice: "I am not able to advise on treatment, but the doctor will at your visit. Shall I find you the earliest appointment?",
      timeNotCaught: "Sorry, I did not catch a time. ",
      hours: "We are open {0} Would you like an appointment?",
      fee: "It is {0}. Treatment costs depend on what the doctor finds. Would you like an appointment?",
      address: "We are at {0}. Would you like an appointment?",
      cancelHelp: "I can help with that. Could you tell me the phone number the booking is under? In this simple version, please use the Diary to cancel.",
      thanks: "Thank you for calling {0}. Take care.",
      fallback: "I can book an appointment, or tell you our hours, fee and address. How can I help?"
    },
    hi: {
      or: "या",
      needDay: "ज़रूर। आप किस दिन आना चाहेंगे?",
      offerFree: "{0} को मेरे पास {1} का समय खाली है। आप कौन सा समय लेना चाहेंगे?",
      offerNone: "{0} को कोई समय खाली नहीं है। अगला खाली समय {1} को {2} पर है। क्या मैं वह समय ले लूँ, या कोई और समय आपको ठीक रहेगा?",
      timeNotFree: "{0} खाली नहीं है। ",
      askName: "क्या आप बता सकते हैं, आपका पूरा नाम क्या है?",
      askPhone: "और पुष्टि वाले संदेश के लिए आपका फ़ोन नंबर क्या है?",
      askReason: "संक्षेप में बताइए, आप डॉक्टर को क्या दिखाना चाहेंगे?",
      confirm: "तो यह है: {0}, {1} को {2} पर, {3} के लिए। क्या मैं इसे बुक कर दूँ?",
      booked: "हो गया। आपका अपॉइंटमेंट {0} के लिए बुक हो गया है, टोकन {1}। पुष्टि का संदेश भेजा जा रहा है। क्या और कुछ चाहिए?",
      changeTime: "कोई बात नहीं। आप कौन सा दिन और समय चाहेंगे?",
      emergency: "यह गंभीर लग रहा है। कृपया तुरंत नज़दीकी आपातकालीन विभाग में जाएँ या अपने स्थानीय आपातकालीन नंबर पर कॉल करें। मैं डॉक्टर के लिए कॉलबैक का नोट भी छोड़ सकता हूँ।",
      noAdvice: "मैं इलाज के बारे में सलाह नहीं दे सकता, लेकिन डॉक्टर आपकी मुलाक़ात पर सलाह देंगे। क्या मैं आपके लिए सबसे पहला अपॉइंटमेंट खोजूँ?",
      timeNotCaught: "माफ़ कीजिए, मुझे समय समझ नहीं आया। ",
      hours: "हम खुले हैं: {0} क्या आप अपॉइंटमेंट लेना चाहेंगे?",
      fee: "शुल्क {0} है। इलाज का खर्च डॉक्टर की जाँच के बाद पता चलेगा। क्या आप अपॉइंटमेंट लेना चाहेंगे?",
      address: "हम {0} पर हैं। क्या आप अपॉइंटमेंट लेना चाहेंगे?",
      cancelHelp: "मैं इसमें मदद कर सकता हूँ। क्या आप बता सकते हैं कि बुकिंग किस फ़ोन नंबर पर है? इस सरल संस्करण में कृपया रद्द करने के लिए डायरी का उपयोग करें।",
      thanks: "{0} पर कॉल करने के लिए धन्यवाद। अपना ध्यान रखिए।",
      fallback: "मैं अपॉइंटमेंट बुक कर सकता हूँ, या हमारे समय, शुल्क और पते की जानकारी दे सकता हूँ। मैं आपकी किस प्रकार मदद कर सकता हूँ?"
    },
    "hi-Latn": {
      or: "ya",
      needDay: "Zaroor. Aap kis din aana chahenge?",
      offerFree: "{0} ko mere paas {1} ka samay khaali hai. Aap kaunsa samay lena chahenge?",
      offerNone: "{0} ko koi samay khaali nahi hai. Agla khaali samay {1} ko {2} par hai. Kya main woh samay le loon, ya koi aur samay aapko theek rahega?",
      timeNotFree: "{0} khaali nahi hai. ",
      askName: "Kya aap bata sakte hain, aapka poora naam kya hai?",
      askPhone: "Aur pushti wale sandesh ke liye aapka phone number kya hai?",
      askReason: "Sankshep mein bataiye, aap doctor ko kya dikhana chahenge?",
      confirm: "Toh yeh hai: {0}, {1} ko {2} par, {3} ke liye. Kya main ise book kar doon?",
      booked: "Ho gaya. Aapka appointment {0} ke liye book ho gaya hai, token {1}. Pushti ka sandesh bheja ja raha hai. Kya aur kuch chahiye?",
      changeTime: "Koi baat nahi. Aap kaunsa din aur samay chahenge?",
      emergency: "Yeh gambhir lag raha hai. Kripya turant nazdeeki aapaatkaaleen vibhaag mein jaayein ya apne sthaniya aapaatkaaleen number par call karein. Main doctor ke liye callback ka note bhi chhod sakta hoon.",
      noAdvice: "Main ilaaj ke baare mein salaah nahi de sakta, lekin doctor aapki mulaqat par salaah denge. Kya main aapke liye sabse pehla appointment khojoon?",
      timeNotCaught: "Maaf kijiye, mujhe samay samajh nahi aaya. ",
      hours: "Hum khule hain: {0} Kya aap appointment lena chahenge?",
      fee: "Shulk {0} hai. Ilaaj ka kharch doctor ki jaanch ke baad pata chalega. Kya aap appointment lena chahenge?",
      address: "Hum {0} par hain. Kya aap appointment lena chahenge?",
      cancelHelp: "Main ismein madad kar sakta hoon. Kya aap bata sakte hain ki booking kis phone number par hai? Is saral version mein kripya radd karne ke liye diary ka upyog karein.",
      thanks: "{0} par call karne ke liye dhanyavaad. Apna dhyaan rakhiye.",
      fallback: "Main appointment book kar sakta hoon, ya humare samay, shulk aur pate ki jaankari de sakta hoon. Main aapki kis prakar madad kar sakta hoon?"
    },
    bn: {
      or: "বা",
      needDay: "অবশ্যই। আপনি কোন দিন আসতে চান?",
      offerFree: "{0} তারিখে আমার কাছে {1} সময় ফাঁকা আছে। আপনি কোন সময়টি নিতে চান?",
      offerNone: "{0} তারিখে কোনো সময় ফাঁকা নেই। পরবর্তী ফাঁকা সময় {1} তারিখে {2} টায় আছে। আমি কি সেই সময়টি নেব, নাকি অন্য সময় আপনার সুবিধা হবে?",
      timeNotFree: "{0} সময়টি ফাঁকা নেই। ",
      askName: "আপনি কি বলতে পারেন, আপনার পুরো নাম কী?",
      askPhone: "আর নিশ্চিতকরণ বার্তার জন্য আপনার ফোন নম্বর কী?",
      askReason: "সংক্ষেপে বলুন, আপনি ডাক্তারকে কী দেখাতে চান?",
      confirm: "তাহলে এটি হলো: {0}, {1} তারিখে {2} টায়, {3} এর জন্য। আমি কি এটি বুক করব?",
      booked: "হয়ে গেছে। আপনার অ্যাপয়েন্টমেন্ট {0} তারিখে বুক হয়েছে, টোকেন {1}। নিশ্চিতকরণ বার্তা পাঠানো হচ্ছে। আর কিছু লাগবে?",
      changeTime: "কোনো সমস্যা নেই। আপনি কোন দিন ও সময় চান?",
      emergency: "এটি জরুরি মনে হচ্ছে। অনুগ্রহ করে এখনই নিকটতম জরুরি বিভাগে যান বা আপনার স্থানীয় জরুরি নম্বরে কল করুন। আমি ডাক্তারের জন্য কলব্যাকের একটি নোটও রাখতে পারি।",
      noAdvice: "আমি চিকিৎসা সম্পর্কে পরামর্শ দিতে পারি না, তবে ডাক্তার আপনার দেখা করার সময় পরামর্শ দেবেন। আমি কি আপনার জন্য সবচেয়ে প্রথম অ্যাপয়েন্টমেন্ট খুঁজব?",
      timeNotCaught: "দুঃখিত, আমি সময়টি বুঝতে পারিনি। ",
      hours: "আমরা খোলা আছি: {0} আপনি কি অ্যাপয়েন্টমেন্ট নিতে চান?",
      fee: "ফি {0}। চিকিৎসার খরচ ডাক্তারের পরীক্ষার পর জানা যাবে। আপনি কি অ্যাপয়েন্টমেন্ট নিতে চান?",
      address: "আমরা {0} ঠিকানায় আছি। আপনি কি অ্যাপয়েন্টমেন্ট নিতে চান?",
      cancelHelp: "আমি এতে সাহায্য করতে পারি। আপনি কি বলতে পারেন বুকিংটি কোন ফোন নম্বরে আছে? এই সহজ সংস্করণে অনুগ্রহ করে বাতিল করতে ডায়েরি ব্যবহার করুন।",
      thanks: "{0} এ কল করার জন্য ধন্যবাদ। নিজের যত্ন নিন।",
      fallback: "আমি অ্যাপয়েন্টমেন্ট বুক করতে পারি, অথবা আমাদের সময়, ফি ও ঠিকানা জানাতে পারি। আমি কীভাবে সাহায্য করতে পারি?"
    },
    "bn-Latn": {
      or: "ba",
      needDay: "Obosshoi. Apni kon din ashte chan?",
      offerFree: "{0} tarikh e amar kache {1} somoy faka ache. Apni kon somoyti nite chan?",
      offerNone: "{0} tarikh e kono somoy faka nei. Poroborti faka somoy {1} tarikh e {2} tay ache. Ami ki sei somoyti nebo, naki onno somoy apnar subidha hobe?",
      timeNotFree: "{0} somoyti faka nei. ",
      askName: "Apni ki bolte paren, apnar puro naam ki?",
      askPhone: "Ar nischitkaron bartar jonno apnar phone number ki?",
      askReason: "Songkhepe bolun, apni daktarke ki dekhate chan?",
      confirm: "Tahole eti holo: {0}, {1} tarikh e {2} tay, {3} er jonno. Ami ki eti book korbo?",
      booked: "Hoy geche. Apnar appointment {0} tarikh e book hoyeche, token {1}. Nischitkaron barta pathano hocche. Ar kichu lagbe?",
      changeTime: "Kono somossa nei. Apni kon din o somoy chan?",
      emergency: "Eti joruri mone hocche. Onugroho kore ekhoni nikototom joruri bibhage jan ba apnar sthanio joruri nombore call korun. Ami daktarer jonno callback er ekti note o rakhte pari.",
      noAdvice: "Ami chikitsa somporke poramorsho dite pari na, tobe daktar apnar dekha korar somoy poramorsho deben. Ami ki apnar jonno sobcheye prothom appointment khujbo?",
      timeNotCaught: "Dukhito, ami somoyti bujhte parini. ",
      hours: "Amra khola achi: {0} Apni ki appointment nite chan?",
      fee: "Fee {0}. Chikitsar khoroch daktarer porikkhar por jana jabe. Apni ki appointment nite chan?",
      address: "Amra {0} thikanay achi. Apni ki appointment nite chan?",
      cancelHelp: "Ami ete sahajyo korte pari. Apni ki bolte paren bookingti kon phone nombore ache? Ei sohoj version e onugroho kore batil korte diary byabohar korun.",
      thanks: "{0} e call korar jonno dhonnobad. Nijer jotno nin.",
      fallback: "Ami appointment book korte pari, othoba amader somoy, fee o thikana janate pari. Ami kibhabe sahajyo korte pari?"
    }
  };
  var YES_RE = /(?:\b(?:yes|yeah|yep|ok|okay|sure|please|book|correct|right|haan|han|hyan|ji|theek|thik|accha|achcha|bilkul|zaroor|hobe|korbo|korun|koro|obossoi)\b|हाँ|ठीक है|अच्छा|ज़रूर|कर\s*दो|হ্যাঁ|ঠিক আছে|আচ্ছা|হবে|করুন|অবশ্যই)/i;
  var NO_RE = /(?:\b(?:no|not|wrong|change|nahi|na|mat)\b|hobe\s+na|lagbe\s+na|chahiye\s+nahi|होगा\s*नहीं|नहीं|मत|না)/i;
  var CANCEL_RE = /(?:\b(?:cancel|radd|batil|band karo|band kar)\b|रद्द|बंद कर|বাতিল)/i;
  function Scripted(s, onChange) {
    var f = { step: "open", date: null, time: null, name: null, phone: null, reason: null, lang: "en" };
    function phrases() { return LOC[f.lang] || LOC.en; }
    function offer() {
      var free = freeSlots(s, f.date);
      if (f.time === "morning") free = free.filter(function (t) { return t < "13:00"; });
      if (f.time === "evening") free = free.filter(function (t) { return t >= "13:00"; });
      f.time = null;
      if (!free.length) {
        var next = nextOpenDay(s, addDays(f.date, 1));
        var was = f.date; f.date = next;
        return fmt(phrases().offerNone, [niceDay(was, s.now), niceDay(next, s.now), nice12(freeSlots(s, next)[0])]);
      }
      f.step = "time";
      return fmt(phrases().offerFree, [niceDay(f.date, s.now), free.slice(0, 3).map(nice12).join(", ").replace(/, ([^,]*)$/, " " + phrases().or + " $1")]);
    }
    function next() {
      if (!f.date) { f.step = "day"; return phrases().needDay; }
      if (!f.time || f.time === "morning" || f.time === "evening") return offer();
      if (freeSlots(s, f.date).indexOf(f.time) < 0) { var t = f.time; f.time = null; return fmt(phrases().timeNotFree, [nice12(t)]) + offer(); }
      if (!f.name) { f.step = "name"; return phrases().askName; }
      if (!f.phone) { f.step = "phone"; return phrases().askPhone; }
      if (!f.reason) { f.step = "reason"; return phrases().askReason; }
      f.step = "confirm";
      return fmt(phrases().confirm, [f.name, niceDay(f.date, s.now), nice12(f.time), f.reason]);
    }
    this.reply = function (text) {
      var t = normalizeDigits(String(text).trim()), low = t.toLowerCase();
      var detected = detectLang(t);
      if (detected) f.lang = detected;
      if (EMERGENCY.test(t)) return phrases().emergency;
      if (/(?:\b(?:pain ?killer|medicine|tablet|antibiotic|what should i take|home remedy|dawai|dawa|oshudh|oushudh)\b|दवा|दवाई|ওষুধ)/i.test(t) && f.step === "open")
        return phrases().noAdvice;
      if (f.step === "confirm") {
        if (NO_RE.test(t)) { f.time = null; f.step = "time"; return phrases().changeTime; }
        if (YES_RE.test(t)) {
          try {
            var lang = f.lang;
            var a = book(s, { name: f.name, phone: f.phone, date: f.date, time: f.time, reason: f.reason, source: "Phone call" });
            if (onChange) onChange();
            f = { step: "open", lang: lang };
            return fmt(phrases().booked, [niceWhen(a.start, s.now), a.token]);
          } catch (e) { f.time = null; return e.message + " " + offer(); }
        }
      }
      if (f.step === "open" && CANCEL_RE.test(t)) return phrases().cancelHelp;
      var day = parseDay(t, s.now), time = parseTime(t);
      var nameM = /(?:my name is|this is|i am|i'm|name's)\s+([a-z][a-z .'-]{1,40}?)(?=[,.]|\s+and\b|\s+my\b|$)/i.exec(t);
      var nameM2 = /(?:mera naam|amar naam)\s+([a-z][a-z .'-]{1,40}?)(?=\s+(?:hai|ache|hobe|chahiye|lagbe)\b|[,.।]|$)/i.exec(t);
      var nameM3 = /(?:मेरा नाम|আমার নাম)\s+([^\n,।.]+?)(?=\s+(?:है|আছে|चाहिए|লাগবে)|[,.।]|$)/.exec(t);
      var phoneM = /(\+?\d[\d\s-]{7,}\d)/.exec(t);
      if (day) f.date = day;
      if (time) f.time = time;
      if (nameM && !/\b(calling|looking|having|in pain)\b/i.test(nameM[1])) f.name = nameM[1].trim().replace(/\b\w/g, function (c) { return c.toUpperCase(); });
      else if (nameM2) f.name = nameM2[1].trim().replace(/\b\w/g, function (c) { return c.toUpperCase(); });
      else if (nameM3) f.name = nameM3[1].trim();
      if (phoneM) f.phone = phoneM[1].trim();
      var wantsBooking = /\b(appointment|book|see the doctor|come in|visit|check.?up|slot|schedule|chahiye|chaiye|chaahiye|dikhana|dikha|mulakat|mulaqat|lagbe|dekhate|dekhabo|dekhbo)\b/.test(low) ||
        /(?:दिखाना|मुलाक़ात|अपॉइंटमेंट|দেখাতে|দেখাব|অ্যাপয়েন্টমেন্ট|লাগবে)/.test(t);
      if (f.step === "name" && !f.name && !phoneM && t.length < 50) f.name = t.replace(/[.,!।]/g, "").replace(/\b\w/g, function (c) { return c.toUpperCase(); });
      else if (f.step === "reason" && !f.reason) f.reason = t.replace(/[.!।]$/, "").toLowerCase();
      else if (f.step === "time" && !time && !day) return phrases().timeNotCaught + offer();
      if (f.step === "open" && !wantsBooking && !day && !time) {
        if (/(?:\b(?:open|hours?|timings?|closed?|when|khulta|kab khulta|samay|somoy)\b|समय|खुला|সময়|খোলা)/i.test(t)) return fmt(phrases().hours, [s.clinic.hoursText]);
        if (/(?:\b(?:fee|cost|charge|price|how much|kitna|koto|taka|paisa)\b|शुल्क|फीस|ফি|টাকা|কত)/i.test(t)) return fmt(phrases().fee, [s.clinic.fee]);
        if (/(?:\b(?:where|address|location|located|kahan|pata|thikana)\b|पता|ठिकाना|কোথায়|ঠিকানা)/i.test(t)) return fmt(phrases().address, [s.clinic.address]);
        if (CANCEL_RE.test(t)) return phrases().cancelHelp;
        if (/(?:\b(?:thanks|thank you|bye|nothing|no|dhanyavaad|dhonnobad|shukriya)\b|धन्यवाद|शुक्रिया|ধন্যবাদ)/i.test(t)) return fmt(phrases().thanks, [s.clinic.name]);
        return phrases().fallback;
      }
      if (!f.reason) {
        var r = /\b(daant me dard|dant me dard|daate betha|date betha|tooth ?ache|pain|cleaning|scaling|filling|braces|check.?up|root canal|extraction|cavity|bleeding gums|sensitivity|crown|implant|whitening|dard|betha|byatha)\b/i.exec(t) ||
          /(दांत में दर्द|दर्द|দাঁতে ব্যথা|ব্যথা)/.exec(t);
        if (r) f.reason = r[0].toLowerCase();
      }
      return next();
    };
  }

  var api = {
    createState: createState, slotsFor: slotsFor, freeSlots: freeSlots, nextOpenDay: nextOpenDay, book: book, cancel: cancel,
    findAppointments: findAppointments, takeMessage: takeMessage, advance: advance, stats: stats, isOpenNow: isOpenNow,
    reviewPolicy: reviewPolicy, REVIEW_RULES: REVIEW_RULES, messageText: messageText, messageLabel: messageLabel,
    rules: rules, tools: tools, Scripted: Scripted, parseDay: parseDay, parseTime: parseTime, detectLang: detectLang, normalizeDigits: normalizeDigits,
    iso: iso, hm: hm, at: at, addDays: addDays, addMin: addMin, nice12: nice12, niceDay: niceDay, niceWhen: niceWhen,
    WEEKDAYS: WEEKDAYS
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ClinicEngine = api;
})(typeof window !== "undefined" ? window : globalThis);
