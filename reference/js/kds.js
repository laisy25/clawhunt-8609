/* 巷口小馆 · kds.js (后厨出餐台) */
(function () {
  "use strict";

  var DATA = window.SHDC_DATA;
  var P = window.SHDCPricing;
  var A = window.SHDCAvailability;
  var menu = DATA.menu;
  var restaurant = menu.restaurant;
  var overtimeMinutes = restaurant.overtimeMinutes || 15;

  var params = new URLSearchParams(window.location.search);
  var clockParam = params.get("clock");
  var fixedClock = A.parseClock(clockParam) !== null;
  var minutes = fixedClock ? A.parseClock(clockParam) : localMinutes();

  var store = window.SHDCStore.createStore({ menu: menu });
  var ITEM_BY_ID = {};
  menu.items.forEach(function (item) { ITEM_BY_ID[item.id] = item; });
  var currentState = null;
  var previousOrderIds = null;
  var toastTimer = null;

  var el = {
    clock: document.getElementById("kds-clock"),
    stats: {
      waiting: document.querySelector('[data-testid="stat-waiting"]'),
      queued: document.querySelector('[data-testid="stat-queued"]'),
      cooking: document.querySelector('[data-testid="stat-cooking"]'),
      ready: document.querySelector('[data-testid="stat-ready"]'),
      overtime: document.querySelector('[data-testid="stat-overtime"]'),
    },
    tickets: document.getElementById("tickets"),
    empty: document.getElementById("kds-empty"),
    soldout: document.getElementById("soldout-list"),
    toast: document.getElementById("kds-toast"),
    live: document.getElementById("kds-live"),
    storageBanner: document.getElementById("storage-banner"),
  };

  var STATUS_LABEL = {
    waiting: "待起菜",
    queued: "待制作",
    cooking: "制作中",
    ready: "已出餐",
    void: "已退菜",
  };

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function format(cents) { return P.formatYuan(cents); }

  function localMinutes() {
    var now = new Date();
    return now.getHours() * 60 + now.getMinutes();
  }

  function refreshClock() {
    if (fixedClock) return;
    var next = localMinutes();
    if (next === minutes) return;
    minutes = next;
    renderAll(store.getState());
  }

  function toast(message) {
    el.toast.textContent = message;
    el.toast.classList.add("is-visible");
    if (toastTimer) window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () {
      el.toast.classList.remove("is-visible");
    }, 2600);
  }

  function cssEscape(value) {
    if (window.CSS && typeof window.CSS.escape === "function") return window.CSS.escape(value);
    return String(value).replace(/["\\]/g, "\\$&");
  }

  function focusSelector() {
    var node = document.activeElement;
    if (!node || node === document.body) return null;
    return node.getAttribute("data-focus-key") || node.getAttribute("data-testid") || null;
  }

  function focusByKey(key) {
    if (!key) return;
    var target = document.querySelector(
      "[data-focus-key='" + cssEscape(key) + "'],[data-testid='" + cssEscape(key) + "']"
    );
    if (target && !target.disabled) {
      try { target.focus({ preventScroll: true }); } catch (err) { target.focus(); }
    }
  }

  function isOpenOrder(order) {
    return order.lines.some(function (line) {
      return line.status === "waiting" || line.status === "queued" || line.status === "cooking";
    });
  }

  function elapsedFor(order) {
    return Math.max(0, minutes - order.placedAtMinutes);
  }

  function isOvertime(order, open) {
    return open && elapsedFor(order) > overtimeMinutes;
  }

  function renderAll(state) {
    currentState = state;
    var activeKey = focusSelector();
    var activeNode = document.activeElement;

    if (el.storageBanner) el.storageBanner.hidden = store.isStorageAvailable();
    if (el.clock) el.clock.textContent = A.formatClock(minutes);

    var stats = { waiting: 0, queued: 0, cooking: 0, ready: 0, overtime: 0 };
    state.orders.forEach(function (order) {
      var open = isOpenOrder(order);
      order.lines.forEach(function (line) {
        if (Object.prototype.hasOwnProperty.call(stats, line.status)) stats[line.status] += 1;
      });
      if (isOvertime(order, open)) stats.overtime += 1;
    });
    Object.keys(el.stats).forEach(function (key) {
      if (!el.stats[key]) return;
      el.stats[key].setAttribute("data-count", String(stats[key]));
      el.stats[key].textContent = String(stats[key]);
    });

    renderTickets(state);
    renderSoldout(state);

    var ids = state.orders.map(function (order) { return order.id; });
    if (previousOrderIds !== null) {
      var fresh = ids.filter(function (id) { return previousOrderIds.indexOf(id) < 0; });
      if (fresh.length) el.live.textContent = "新订单 " + fresh.join("、");
    }
    previousOrderIds = ids;

    if (activeNode && !document.body.contains(activeNode) && activeKey) {
      focusByKey(activeKey);
    }
  }

  function ticketHtml(order) {
    var open = isOpenOrder(order);
    var elapsed = elapsedFor(order);
    var overtime = isOvertime(order, open);
    var waitingLines = order.lines.filter(function (line) { return line.status === "waiting"; });
    var voidRefund = order.lines.reduce(function (sum, line) {
      return sum + (line.status === "void" ? line.unitCents * line.qty : 0);
    }, 0);
    var totalQty = order.lines.reduce(function (sum, line) {
      return sum + (line.status === "void" ? 0 : line.qty);
    }, 0);

    var lines = order.lines.map(function (line) {
      var mods = (line.modifiers || []).map(function (m) { return m.label; }).join(" · ");
      var note = line.note ? "备注：" + line.note : "";
      var actions = "";
      if (line.status === "waiting") {
        actions = '<button type="button" class="kds-btn kds-btn-ghost" data-testid="void-' + esc(line.lineId) +
          '" data-void-line="' + esc(line.lineId) + '" data-focus-key="void-' + esc(line.lineId) + '">退菜</button>';
      } else if (line.status === "queued") {
        actions = '<button type="button" class="kds-btn kds-btn-primary" data-testid="start-' + esc(line.lineId) +
          '" data-start-line="' + esc(line.lineId) + '" data-focus-key="start-' + esc(line.lineId) + '">开始制作</button>' +
          '<button type="button" class="kds-btn kds-btn-ghost" data-testid="void-' + esc(line.lineId) +
          '" data-void-line="' + esc(line.lineId) + '" data-focus-key="void-' + esc(line.lineId) + '">退菜</button>';
      } else if (line.status === "cooking") {
        actions = '<button type="button" class="kds-btn kds-btn-primary" data-testid="serve-' + esc(line.lineId) +
          '" data-serve-line="' + esc(line.lineId) + '" data-focus-key="serve-' + esc(line.lineId) + '">出餐</button>';
      }
      return '<li class="ticket-line" data-testid="kds-line" data-line-id="' + esc(line.lineId) +
        '" data-item-id="' + esc(line.itemId) + '" data-status="' + esc(line.status) + '">' +
        '<div class="ticket-line-main">' +
        '<p class="ticket-line-name">' + esc(line.name) + ' <span class="ticket-qty">× ' + line.qty + '</span>' +
        '<span class="ticket-status">' + esc(STATUS_LABEL[line.status] || line.status) + '</span></p>' +
        '<p class="ticket-line-mod">' + esc(mods) + (note ? ' · ' + esc(note) : '') + '</p>' +
        '</div>' +
        (actions ? '<div class="ticket-line-actions">' + actions + '</div>' : '') +
        '</li>';
    }).join("");

    var fire = waitingLines.length
      ? '<button type="button" class="kds-btn kds-btn-primary" data-testid="ticket-fire-' + esc(order.id) +
        '" data-fire-order="' + esc(order.id) + '" data-focus-key="ticket-fire-' + esc(order.id) + '">起菜（' +
        waitingLines.length + ' 项）</button>'
      : "";
    var badge = overtime
      ? '<span class="kds-badge kds-badge-danger" data-testid="overtime-' + esc(order.id) +
        '">超时 ' + elapsed + ' 分</span>'
      : "";
    var refund = voidRefund > 0
      ? '<span class="kds-refund">退菜退款 ' + format(voidRefund) + '</span>'
      : "";

    return '<article class="ticket' + (open ? "" : " is-done") + '" data-testid="ticket-' + esc(order.id) +
      '" data-order-id="' + esc(order.id) + '" data-overtime="' + (overtime ? "true" : "false") +
      '" data-open="' + (open ? "true" : "false") + '">' +
      '<header class="ticket-head">' +
      '<div><p class="ticket-table">' + (order.mode === "takeaway" ? "外带自取" : esc(order.tableLabel)) + '</p>' +
      '<h3 class="ticket-id">' + esc(order.id) + '</h3></div>' +
      '<div class="ticket-time"><span>' + esc(order.placedAtLabel) + '</span>' +
      '<span>' + (open ? "已等 " + elapsed + " 分" : "已完成") + '</span>' + badge + '</div>' +
      '</header>' +
      '<p class="ticket-meta">共 ' + totalQty + ' 份 · 合计 <strong>' + format(order.totalCents) + '</strong>' +
      (order.member ? ' · 会员价' : '') +
      (order.couponName ? ' · 券：' + esc(order.couponName) : '') +
      (order.mode === "takeaway" ? ' · 打包费 ' + format(order.packagingFee) : ' · 服务费 ' + format(order.serviceCharge)) +
      '</p>' +
      '<ul class="ticket-lines">' + lines + '</ul>' +
      '<footer class="ticket-foot">' + fire + refund +
      (!open ? '<span class="ticket-done">已完成</span>' : '') + '</footer>' +
      '</article>';
  }

  function renderTickets(state) {
    var decorated = state.orders.map(function (order) {
      return { order: order, open: isOpenOrder(order) };
    });
    decorated.sort(function (a, b) {
      if (a.open !== b.open) return a.open ? -1 : 1;
      return b.order.seq - a.order.seq;
    });
    el.tickets.innerHTML = decorated.map(function (entry) { return ticketHtml(entry.order); }).join("");
    el.empty.hidden = decorated.length > 0;
    el.empty.style.display = decorated.length > 0 ? "none" : "";
  }

  function renderSoldout(state) {
    var groups = [];
    menu.categories.forEach(function (category) {
      var items = menu.items.filter(function (item) { return item.category === category.id; });
      if (!items.length) return;
      var rows = items.map(function (item) {
        var soldOut = state.soldOut[item.id] === true;
        var stock = state.stock[item.id] == null ? item.stock : state.stock[item.id];
        return '<div class="soldout-row" data-testid="soldout-row-' + esc(item.id) + '">' +
          '<span class="soldout-name">' + esc(item.name) + '<small>剩 ' + stock + '</small></span>' +
          '<button type="button" class="kds-btn ' + (soldOut ? "kds-btn-primary" : "kds-btn-ghost") +
          '" data-testid="soldout-' + esc(item.id) + '" data-soldout-item="' + esc(item.id) +
          '" data-focus-key="soldout-' + esc(item.id) + '" aria-pressed="' + (soldOut ? "true" : "false") +
          '">' + (soldOut ? "恢复" : "停售") + '</button></div>';
      }).join("");
      groups.push('<section class="soldout-group"><h3>' + esc(category.name) + '</h3>' + rows + '</section>');
    });
    el.soldout.innerHTML = groups.join("");
  }

  function findLine(order, lineId) {
    var found = null;
    order.lines.forEach(function (line) {
      if (line.lineId === lineId) found = line;
    });
    return found;
  }

  function mutateAction(action) {
    var message = null;
    var next = store.update(function (state) {
      var result = action(state);
      if (result && result.message) message = result.message;
      return result && result.changed !== false;
    });
    if (next) renderAll(next);
    if (message) toast(message);
    return next;
  }

  el.tickets.addEventListener("click", function (event) {
    var fire = event.target.closest ? event.target.closest("[data-fire-order]") : null;
    if (fire) {
      var orderId = fire.getAttribute("data-fire-order");
      mutateAction(function (state) {
        var order = null;
        state.orders.forEach(function (entry) { if (entry.id === orderId) order = entry; });
        if (!order) return { changed: false, message: "订单不存在。" };
        var count = 0;
        order.lines.forEach(function (line) {
          if (line.status === "waiting") { line.status = "queued"; count += 1; }
        });
        return { changed: count > 0, message: count > 0 ? "已起菜：" + orderId : "没有待起菜的菜品。" };
      });
      return;
    }
    var start = event.target.closest ? event.target.closest("[data-start-line]") : null;
    if (start) {
      var startLineId = start.getAttribute("data-start-line");
      mutateAction(function (state) {
        var target = null;
        var order = null;
        state.orders.forEach(function (entry) {
          var line = findLine(entry, startLineId);
          if (line) { target = line; order = entry; }
        });
        if (!target || !order) return { changed: false, message: "菜品不存在。" };
        if (target.status !== "queued") return { changed: false, message: "当前状态不能开始制作。" };
        target.status = "cooking";
        return { changed: true, message: "开始制作：" + target.name };
      });
      return;
    }
    var serve = event.target.closest ? event.target.closest("[data-serve-line]") : null;
    if (serve) {
      var serveLineId = serve.getAttribute("data-serve-line");
      mutateAction(function (state) {
        var target = null;
        var order = null;
        state.orders.forEach(function (entry) {
          var line = findLine(entry, serveLineId);
          if (line) { target = line; order = entry; }
        });
        if (!target || !order) return { changed: false, message: "菜品不存在。" };
        if (target.status !== "cooking") return { changed: false, message: "当前状态不能出餐。" };
        target.status = "ready";
        return { changed: true, message: "已出餐：" + target.name };
      });
      return;
    }
    var voidBtn = event.target.closest ? event.target.closest("[data-void-line]") : null;
    if (voidBtn) {
      var voidLineId = voidBtn.getAttribute("data-void-line");
      mutateAction(function (state) {
        var target = null;
        var order = null;
        state.orders.forEach(function (entry) {
          var line = findLine(entry, voidLineId);
          if (line) { target = line; order = entry; }
        });
        if (!target || !order) return { changed: false, message: "菜品不存在。" };
        if (target.status !== "waiting" && target.status !== "queued") {
          return { changed: false, message: "已开始制作或已出餐的菜品不能退。" };
        }
        target.status = "void";
        target.voidedAtMinutes = minutes;
        var currentStock = state.stock[target.itemId] == null
          ? ITEM_BY_ID[target.itemId].stock
          : state.stock[target.itemId];
        state.stock[target.itemId] = currentStock + target.qty;
        return { changed: true, message: "已退菜：" + target.name + "，库存已回补 " + target.qty + " 份。" };
      });
      return;
    }
  });

  el.soldout.addEventListener("click", function (event) {
    var button = event.target.closest ? event.target.closest("[data-soldout-item]") : null;
    if (!button) return;
    var itemId = button.getAttribute("data-soldout-item");
    mutateAction(function (state) {
      var item = ITEM_BY_ID[itemId];
      if (!item) return { changed: false, message: "菜品不存在。" };
      var nextValue = !(state.soldOut[itemId] === true);
      state.soldOut[itemId] = nextValue;
      return { changed: true, message: (nextValue ? "已停售：" : "已恢复：") + item.name };
    });
  });

  store.subscribe(function (snapshot) {
    renderAll(snapshot);
  });
  renderAll(store.getState());
  if (!fixedClock) {
    window.setInterval(refreshClock, 30000);
  }
})();
