/* 巷口小馆 · store.js
 * Versioned localStorage state with a same-origin BroadcastChannel sync.
 * Falls back to in-memory state when storage is blocked, and reports that
 * condition to the UI. No network, no cookies, no secrets.
 */
(function (root) {
  "use strict";

  var STATE_KEY = "shdc:v1:state";
  var CHANNEL_NAME = "shdc:v1";

  function clone(value) {
    return JSON.parse(JSON.stringify(value));
  }

  function isInt(n) {
    return typeof n === "number" && Number.isInteger(n);
  }

  function createStore(options) {
    var menu = options.menu;
    var key = options.storageKey || STATE_KEY;
    var memory = null;
    var storageOk = true;
    var listeners = [];
    var channel = null;

    function itemIndex() {
      var map = {};
      var items = menu.items || [];
      items.forEach(function (item) { map[item.id] = item; });
      return map;
    }

    function defaultState() {
      var byId = itemIndex();
      var soldOut = {};
      var stock = {};
      Object.keys(byId).forEach(function (id) {
        soldOut[id] = !!byId[id].initialSoldOut;
        stock[id] = byId[id].stock;
      });
      return {
        version: 1,
        seq: 0,
        requestSeq: 0,
        member: false,
        mode: "dine_in",
        couponId: null,
        cart: [],
        cartRequestId: null,
        orders: [],
        soldOut: soldOut,
        stock: stock,
      };
    }

    function sanitize(raw) {
      var base = defaultState();
      if (!raw || typeof raw !== "object" || raw.version !== 1) return base;

      base.seq = isInt(raw.seq) && raw.seq >= 0 ? raw.seq : 0;
      base.requestSeq = isInt(raw.requestSeq) && raw.requestSeq >= 0 ? raw.requestSeq : 0;
      base.member = raw.member === true;
      base.mode = raw.mode === "takeaway" ? "takeaway" : "dine_in";
      base.couponId = typeof raw.couponId === "string" ? raw.couponId : null;

      if (Array.isArray(raw.cart)) {
        var seen = {};
        base.cart = raw.cart.filter(function (line) {
          if (!line || typeof line !== "object") return false;
          if (!Object.prototype.hasOwnProperty.call(itemIndex(), line.itemId)) return false;
          if (!isInt(line.qty) || line.qty < 1) return false;
          var ids = Array.isArray(line.modifierIds)
            ? line.modifierIds.filter(function (v) { return typeof v === "string"; })
            : [];
          var note = typeof line.note === "string" ? line.note.trim().slice(0, 80) : "";
          var k = line.itemId + "|" + ids.slice().sort().join(",") + "|" + note;
          if (seen[k]) return false;
          seen[k] = true;
          line.modifierIds = ids;
          line.note = note;
          return true;
        }).map(function (line) {
          return {
            itemId: line.itemId,
            modifierIds: line.modifierIds,
            note: line.note,
            qty: line.qty,
          };
        });
      }

      if (Array.isArray(raw.orders)) {
        base.orders = raw.orders.filter(function (order) {
          return order && typeof order === "object" && typeof order.id === "string" &&
            Array.isArray(order.lines);
        });
      }

      var ids = Object.keys(itemIndex());
      raw.soldOut = raw.soldOut && typeof raw.soldOut === "object" ? raw.soldOut : {};
      raw.stock = raw.stock && typeof raw.stock === "object" ? raw.stock : {};
      ids.forEach(function (id) {
        base.soldOut[id] = Object.prototype.hasOwnProperty.call(raw.soldOut, id)
          ? raw.soldOut[id] === true
          : !!itemIndex()[id].initialSoldOut;
        base.stock[id] = isInt(raw.stock[id]) && raw.stock[id] >= 0
          ? raw.stock[id]
          : itemIndex()[id].stock;
      });

      base.cartRequestId = typeof raw.cartRequestId === "string" ? raw.cartRequestId : null;
      if (base.cart.length === 0) base.cartRequestId = null;
      return base;
    }

    function readRaw() {
      if (!storageOk) return memory;
      try {
        var text = window.localStorage.getItem(key);
        if (text === null) {
          memory = defaultState();
          return memory;
        }
        memory = sanitize(JSON.parse(text));
        return memory;
      } catch (err) {
        if (err && err.name === "SecurityError") {
          storageOk = false;
          if (!memory) memory = defaultState();
          return memory;
        }
        // Corrupt JSON or an I/O failure: keep the session usable in memory.
        if (!memory) memory = defaultState();
        return memory;
      }
    }

    function writeState(next) {
      memory = next;
      if (!storageOk) return false;
      try {
        window.localStorage.setItem(key, JSON.stringify(next));
        return true;
      } catch (err) {
        storageOk = false;
        return false;
      }
    }

    function notify() {
      var snapshot = getState();
      listeners.slice().forEach(function (fn) {
        try { fn(snapshot); } catch (err) { /* keep other listeners alive */ }
      });
    }

    function broadcast(next) {
      if (!channel) return;
      try {
        channel.postMessage({ type: "state", state: next });
      } catch (err) { /* channel closed or serialization failure */ }
    }

    function onRemote(message) {
      if (!message || message.type !== "state") return;
      if (storageOk) {
        // Storage is authoritative; the storage event/BC will converge on it.
        var fresh = readRaw();
        if (fresh) memory = sanitize(fresh);
      } else if (message.state) {
        memory = sanitize(message.state);
      }
      notify();
    }

    function getState() {
      var state = readRaw();
      if (!state) {
        memory = defaultState();
        state = memory;
      }
      return clone(state);
    }

    /**
     * Read fresh state, apply mutator to a clone, persist, broadcast.
     * A mutator returning false aborts the update. Mutators are synchronous.
     */
    function update(mutator) {
      var current = getState();
      var next = clone(current);
      var verdict = mutator(next);
      if (verdict === false) return null;
      next = sanitize(next);
      var saved = writeState(next);
      memory = next;
      broadcast(next);
      return clone(next);
    }

    function reset() {
      var next = defaultState();
      writeState(next);
      broadcast(next);
      notify();
      return clone(next);
    }

    function subscribe(fn) {
      if (typeof fn === "function") listeners.push(fn);
      return function unsubscribe() {
        listeners = listeners.filter(function (entry) { return entry !== fn; });
      };
    }

    // Cross-tab plumbing. Both mechanisms are best-effort and never required
    // for single-tab use.
    try {
      if (typeof window !== "undefined" && "BroadcastChannel" in window) {
        channel = new window.BroadcastChannel(CHANNEL_NAME);
        channel.addEventListener("message", function (event) {
          onRemote(event.data);
        });
      }
    } catch (err) {
      channel = null;
    }
    if (typeof window !== "undefined") {
      window.addEventListener("storage", function (event) {
        if (event && event.key === key) {
          memory = null;
          var state = readRaw();
          if (state) notify();
        }
      });
    }

    // Probe storage early so the UI can show the degraded banner before edits.
    (function probe() {
      try {
        window.localStorage.getItem(key);
      } catch (err) {
        storageOk = false;
      }
      if (memory === null) {
        try {
          memory = readRaw();
        } catch (err2) {
          memory = defaultState();
        }
      }
      if (!memory) memory = defaultState();
      // Make the initial state observable in localStorage even before the
      // first edit. Never overwrite an existing (possibly corrupt) value.
      if (storageOk) {
        try {
          if (window.localStorage.getItem(key) === null) {
            memory = defaultState();
            window.localStorage.setItem(key, JSON.stringify(memory));
          }
        } catch (err3) {
          storageOk = false;
        }
      }
    })();

    return {
      key: key,
      getState: getState,
      update: update,
      subscribe: subscribe,
      reset: reset,
      isStorageAvailable: function () { return storageOk; },
      getDefaultState: function () { return clone(defaultState()); },
      itemById: function (id) { return itemIndex()[id] || null; },
    };
  }

  root.SHDCStore = { createStore: createStore, STATE_KEY: STATE_KEY };
})(typeof window !== "undefined" ? window : globalThis);
