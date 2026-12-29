/* 巷口小馆 · availability.js
 * Pure availability and time-window rules. Shared by browser and Node tests.
 */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.SHDCAvailability = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var REASON_LABELS = {
    available: "",
    sold_out: "今日售罄",
    off_window: "非供应时段",
    out_of_stock: "已售完",
  };

  function isInt(n) {
    return typeof n === "number" && Number.isInteger(n);
  }

  /** Parse "HH:MM" (24h) into minutes of day; returns null if invalid. */
  function parseClock(text) {
    if (typeof text !== "string") return null;
    var m = /^(\d{1,2}):(\d{2})$/.exec(text.trim());
    if (!m) return null;
    var hh = Number(m[1]);
    var mm = Number(m[2]);
    if (hh < 0 || hh > 23 || mm < 0 || mm > 59) return null;
    return hh * 60 + mm;
  }

  function formatClock(minutes) {
    if (!isInt(minutes)) return "";
    var m = ((minutes % 1440) + 1440) % 1440;
    var hh = Math.floor(m / 60);
    var mm = m % 60;
    return String(hh).padStart(2, "0") + ":" + String(mm).padStart(2, "0");
  }

  /** "lunch" | "dinner" | null for a minute-of-day, from menu.windows. */
  function currentWindow(minutes, menu) {
    if (!isInt(minutes)) return null;
    var windows = (menu && menu.windows) || {};
    var keys = ["lunch", "dinner"];
    for (var i = 0; i < keys.length; i += 1) {
      var key = keys[i];
      var w = windows[key];
      if (w && minutes >= w.startMinute && minutes < w.endMinute) return key;
    }
    return null;
  }

  function windowLabel(windowNow, menu) {
    if (!windowNow) return "非供应时段";
    var windows = (menu && menu.windows) || {};
    return windows[windowNow] ? windows[windowNow].label : windowNow;
  }

  function stockOf(item, state) {
    if (state && state.stock && Object.prototype.hasOwnProperty.call(state.stock, item.id)) {
      return state.stock[item.id];
    }
    return item.stock;
  }

  /**
   * Availability precedence: explicit sold-out (KDS 86 / initial) -> service
   * window -> remaining stock. Returned codes are stable for tests.
   */
  function availability(item, state, minutes, menu) {
    if (state && state.soldOut && state.soldOut[item.id] === true) {
      return { available: false, code: "sold_out", label: REASON_LABELS.sold_out };
    }
    var windowNow = currentWindow(minutes, menu);
    var allowed = Array.isArray(item.windows) ? item.windows : ["all"];
    if (allowed.indexOf("all") < 0 && allowed.indexOf(windowNow) < 0) {
      return { available: false, code: "off_window", label: REASON_LABELS.off_window };
    }
    if (stockOf(item, state) <= 0) {
      return { available: false, code: "out_of_stock", label: REASON_LABELS.out_of_stock };
    }
    return { available: true, code: "available", label: REASON_LABELS.available };
  }

  function reasonLabel(code) {
    return REASON_LABELS[code] || "";
  }

  return {
    parseClock: parseClock,
    formatClock: formatClock,
    currentWindow: currentWindow,
    windowLabel: windowLabel,
    stockOf: stockOf,
    availability: availability,
    reasonLabel: reasonLabel,
    REASON_LABELS: REASON_LABELS,
  };
});
