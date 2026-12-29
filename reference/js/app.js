/* 巷口小馆 · app.js (点餐页) */
(function () {
  "use strict";

  var DATA = window.SHDC_DATA;
  var P = window.SHDCPricing;
  var A = window.SHDCAvailability;
  var menu = DATA.menu;
  var promotions = DATA.promotions;
  var restaurant = menu.restaurant;

  var params = new URLSearchParams(window.location.search);
  var tableId = params.get("table") || DATA.tables.defaultTable;
  var table = null;
  DATA.tables.tables.forEach(function (entry) {
    if (entry.id === tableId) table = entry;
  });

  var mainEl = document.getElementById("main");
  if (!table) {
    mainEl.innerHTML = '<section class="fatal" role="alert"><p class="eyebrow">桌台无效</p>' +
      '<h1>请重新扫描桌上的二维码</h1>' +
      '<p>没有找到桌台「' + escapeHtml(tableId) + '」。二维码参数应为 A01–A12。</p></section>';
    var bar = document.querySelector(".cartbar");
    if (bar) bar.hidden = true;
    return;
  }

  var clockParam = params.get("clock");
  var fixedClock = A.parseClock(clockParam) !== null;
  var minutes = fixedClock ? A.parseClock(clockParam) : localMinutes();
  var windowNow = A.currentWindow(minutes, menu);

  var store = window.SHDCStore.createStore({ menu: menu });
  var ITEM_BY_ID = {};
  menu.items.forEach(function (item) { ITEM_BY_ID[item.id] = item; });
  var CATEGORY_BY_ID = {};
  menu.categories.forEach(function (cat) { CATEGORY_BY_ID[cat.id] = cat; });
  var COUPON_BY_ID = {};
  promotions.coupons.forEach(function (coupon) { COUPON_BY_ID[coupon.id] = coupon; });

  var currentState = null;
  var query = "";
  var activeCategory = "all";
  var dialogItemId = null;
  var dishQty = 1;
  var submitting = false;
  var submitCooldownUntil = 0;
  var successOrder = null;
  var splitOrderId = null;
  var splitN = restaurant.splitMin || 2;
  var toastTimer = null;

  var el = {
    tableLabel: document.getElementById("table-label"),
    clockLabel: document.getElementById("clock-label"),
    memberToggle: document.getElementById("member-toggle"),
    modeDine: document.getElementById("mode-dine"),
    modeTakeaway: document.getElementById("mode-takeaway"),
    storageBanner: document.getElementById("storage-banner"),
    search: document.getElementById("search"),
    cats: document.getElementById("cats"),
    menuBody: document.getElementById("menu-body"),
    menuEmpty: document.getElementById("menu-empty"),
    successBanner: document.getElementById("order-success"),
    ordersList: document.getElementById("orders-list"),
    ordersEmpty: document.getElementById("orders-empty"),
    cartOpen: document.getElementById("cart-open"),
    cartCount: document.getElementById("cart-count"),
    cartBarTotal: document.getElementById("cart-bar-total"),
    cartLive: document.getElementById("cart-live"),
    toast: document.getElementById("toast"),
    resetData: document.getElementById("reset-data"),
    dishDialog: document.getElementById("dish-dialog"),
    dishBody: document.getElementById("dish-dialog-body"),
    cartDialog: document.getElementById("cart-dialog"),
    cartBody: document.getElementById("cart-dialog-body"),
    splitDialog: document.getElementById("split-dialog"),
    splitBody: document.getElementById("split-dialog-body"),
  };

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function esc(value) { return escapeHtml(value); }

  function format(cents) { return P.formatYuan(cents); }

  function localMinutes() {
    var now = new Date();
    return now.getHours() * 60 + now.getMinutes();
  }

  function fmtTime(min) { return A.formatClock(min); }

  /** When no fixed ?clock= is given, follow the real wall clock at 30s granularity. */
  function refreshClock() {
    if (fixedClock) return;
    var next = localMinutes();
    if (next === minutes) return;
    minutes = next;
    var nextWindow = A.currentWindow(minutes, menu);
    if (nextWindow !== windowNow) {
      windowNow = nextWindow;
      store.update(function (state) {
        pruneCoupon(state);
        return true;
      });
    }
    renderAll(store.getState());
  }

  function focusSelector() {
    if (!document.activeElement) return null;
    var node = document.activeElement;
    if (!node || node === document.body) return null;
    return node.getAttribute("data-focus-key") || node.getAttribute("data-testid") || null;
  }

  function focusByKey(key) {
    if (!key) return;
    var selector = "[data-focus-key='" + cssEscape(key) + "'],[data-testid='" + cssEscape(key) + "']";
    var target = document.querySelector(selector);
    if (target && !target.disabled) {
      try { target.focus({ preventScroll: true }); } catch (err) { target.focus(); }
    }
  }

  function cssEscape(value) {
    if (window.CSS && typeof window.CSS.escape === "function") return window.CSS.escape(value);
    return String(value).replace(/["\\]/g, "\\$&");
  }

  function toast(message) {
    el.toast.textContent = message;
    el.toast.classList.add("is-visible");
    if (toastTimer) window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () {
      el.toast.classList.remove("is-visible");
    }, 2800);
  }

  function priceFor(state) {
    return P.priceCart({
      lines: state.cart.map(function (line) {
        return {
          itemId: line.itemId,
          modifierIds: line.modifierIds,
          note: line.note,
          qty: line.qty,
        };
      }),
      member: state.member,
      mode: state.mode,
      couponId: state.couponId,
      windowNow: windowNow,
      menu: menu,
      promotions: promotions,
    });
  }

  function pruneCoupon(state) {
    if (!state.couponId) return;
    var priced = priceFor(state);
    if (!priced.couponEligible) state.couponId = null;
  }

  function snapshotCheckout(state) {
    return JSON.stringify({
      cart: state.cart,
      member: state.member,
      mode: state.mode,
      couponId: state.couponId,
    });
  }

  /** Run a checkout-affecting mutation, prune coupons, bump the request id. */
  function transact(mutator) {
    var dropped = false;
    var next = store.update(function (state) {
      var before = snapshotCheckout(state);
      var verdict = mutator(state);
      if (verdict === false) return false;
      var previousCoupon = state.couponId;
      pruneCoupon(state);
      dropped = !!previousCoupon && !state.couponId;
      var after = snapshotCheckout(state);
      if (after !== before) {
        state.requestSeq = (state.requestSeq || 0) + 1;
        state.cartRequestId = "req-" + state.requestSeq;
      }
      return true;
    });
    if (next) {
      renderAll(next);
      if (dropped) toast("所选优惠券当前不可用，已自动取消。");
    }
    return next;
  }

  function cartQtyOf(state, itemId) {
    return state.cart.reduce(function (sum, line) {
      return sum + (line.itemId === itemId ? line.qty : 0);
    }, 0);
  }

  function maxAddFor(state, item, modifierIds, note) {
    var key = P.modifierKey(item.id, modifierIds, note);
    var existingQty = 0;
    state.cart.forEach(function (line) {
      if (P.modifierKey(line.itemId, line.modifierIds, line.note) === key) existingQty += line.qty;
    });
    var byLine = item.maxQty - existingQty;
    var byStock = (state.stock[item.id] == null ? item.stock : state.stock[item.id]) - cartQtyOf(state, item.id);
    return Math.max(0, Math.min(byLine, byStock));
  }

  // ---------------------------------------------------------------------
  // Rendering
  // ---------------------------------------------------------------------
  function renderAll(state) {
    currentState = state;
    var activeKey = focusSelector();
    var activeNode = document.activeElement;

    renderHeader(state);
    renderCategories();
    renderMenu(state);
    renderCartBar(state);
    renderOrders(state);
    if (el.cartDialog.open) renderCart(state);
    if (el.splitDialog.open) fillSplitDialog(state);

    if (activeNode && !document.body.contains(activeNode) && activeKey) {
      focusByKey(activeKey);
    }
  }

  function renderHeader(state) {
    el.tableLabel.textContent = state.mode === "takeaway"
      ? "外带自取"
      : table.id + " · " + table.label;
    el.clockLabel.textContent = A.windowLabel(windowNow, menu) + " · " + fmtTime(minutes);
    el.memberToggle.checked = state.member;
    el.modeDine.setAttribute("aria-pressed", state.mode === "dine_in" ? "true" : "false");
    el.modeTakeaway.setAttribute("aria-pressed", state.mode === "takeaway" ? "true" : "false");
    el.storageBanner.hidden = store.isStorageAvailable();
  }

  function renderCategories() {
    el.cats.querySelectorAll(".cat-chip").forEach(function (button) {
      var active = button.getAttribute("data-cat") === activeCategory;
      button.setAttribute("aria-pressed", active ? "true" : "false");
    });
  }

  function itemMatchesQuery(item, lowered) {
    if (!lowered) return true;
    var category = CATEGORY_BY_ID[item.category];
    var haystack = [
      item.name,
      item.description,
      item.tags.join(" "),
      item.allergens.join(" "),
      category ? category.name : "",
    ].join(" ").toLowerCase();
    return haystack.indexOf(lowered) >= 0;
  }

  function dishCard(item, state) {
    var availability = A.availability(item, state, minutes, menu);
    var showMember = state.member && item.memberPriceCents !== null && item.memberPriceCents !== undefined;
    var nowCents = showMember ? item.memberPriceCents : item.priceCents;
    var memberHint = "";
    if (!state.member && item.memberPriceCents !== null && item.memberPriceCents !== undefined) {
      memberHint = '<span class="price-member-hint">会员 ' + format(item.memberPriceCents) + '</span>';
    }
    var oldPrice = showMember
      ? '<s class="price-old">' + format(item.priceCents) + '</s>'
      : "";
    var tags = item.tags.map(function (tag) {
      return '<span class="tag">' + esc(tag) + '</span>';
    }).join("");
    var stateTag = availability.available
      ? ""
      : '<span class="dish-unavailable">' + esc(availability.label) + '</span>';
    var aria = availability.available
      ? item.name + "，" + (showMember ? "会员价 " : "") + format(nowCents) + "，查看规格"
      : item.name + "，" + availability.label;
    var classes = "dish-card" + (availability.available ? "" : " is-unavailable");
    return '<article class="dish-wrap" data-category="' + esc(item.category) + '">' +
      '<button type="button" class="' + classes + '" data-testid="dish-' + esc(item.id) + '" ' +
      'data-item-id="' + esc(item.id) + '" data-available="' + (availability.available ? "true" : "false") + '" ' +
      'aria-label="' + esc(aria) + '"' + (availability.available ? "" : " disabled") + '>' +
      '<img class="dish-art" src="assets/icons/' + esc(item.icon) + '.svg" alt="" width="72" height="72" loading="lazy">' +
      '<span class="dish-body">' +
      '<span class="dish-head"><span class="dish-title">' + esc(item.name) + '</span>' + stateTag + '</span>' +
      '<span class="dish-desc">' + esc(item.description) + '</span>' +
      '<span class="dish-tags">' + tags + '</span>' +
      '<span class="dish-price"><span class="price-now">' + format(nowCents) + '</span>' + oldPrice + memberHint + '</span>' +
      '</span>' +
      '<span class="dish-arrow" aria-hidden="true">＋</span>' +
      '</button></article>';
  }

  function renderMenu(state) {
    var lowered = query.trim().toLowerCase();
    var groupsHtml = [];
    var anyMatch = false;

    menu.categories.forEach(function (category) {
      if (activeCategory !== "all" && activeCategory !== category.id) return;
      var items = menu.items.filter(function (item) {
        return item.category === category.id && itemMatchesQuery(item, lowered);
      });
      if (items.length === 0) return;
      anyMatch = true;
      groupsHtml.push('<section class="menu-group" aria-labelledby="cat-title-' + esc(category.id) + '">' +
        '<div class="group-head"><h2 id="cat-title-' + esc(category.id) + '">' + esc(category.name) + '</h2>' +
        '<span class="group-sub">' + esc(category.subtitle) + ' · ' + items.length + ' 道</span></div>' +
        '<div class="dish-grid">' + items.map(function (item) { return dishCard(item, state); }).join("") + '</div>' +
        '</section>');
    });

    el.menuBody.innerHTML = groupsHtml.join("");
    el.menuEmpty.hidden = anyMatch;
    el.menuBody.hidden = !anyMatch;
  }

  function renderCartBar(state) {
    var priced = priceFor(state);
    el.cartCount.textContent = String(priced.totalQuantity);
    el.cartBarTotal.setAttribute("data-cents", String(priced.itemSubtotal));
    el.cartBarTotal.textContent = "商品小计 " + format(priced.itemSubtotal);
    el.cartOpen.setAttribute("aria-label", "购物车 " + priced.totalQuantity + " 件，商品小计 " +
      format(priced.itemSubtotal) + "，去结算");
    el.cartLive.textContent = priced.totalQuantity === 0
      ? "购物车为空"
      : "购物车 " + priced.totalQuantity + " 件，商品小计 " + format(priced.itemSubtotal) +
        "，预计应付 " + format(priced.total);
  }

  function orderStatusText(order) {
    var open = 0;
    var voided = 0;
    order.lines.forEach(function (line) {
      if (line.status === "waiting" || line.status === "queued" || line.status === "cooking") open += 1;
      if (line.status === "void") voided += 1;
    });
    if (open > 0) return "后厨处理中 · 待出 " + open + " 项";
    return voided > 0 ? "已完成（含退菜）" : "已完成";
  }

  function visibleOrders(state) {
    return state.orders.filter(function (order) {
      if (state.mode === "takeaway") return order.mode === "takeaway";
      return order.mode === "dine_in" && order.table === table.id;
    }).slice().sort(function (a, b) {
      return b.seq - a.seq;
    });
  }

  var LINE_STATUS = {
    waiting: "待起菜",
    queued: "待制作",
    cooking: "制作中",
    ready: "已出餐",
    void: "已退菜",
  };

  function renderOrders(state) {
    var orders = visibleOrders(state);
    el.ordersEmpty.hidden = orders.length > 0;
    el.ordersList.innerHTML = orders.map(function (order) {
      var lines = order.lines.map(function (line) {
        var mods = (line.modifiers || []).map(function (m) { return m.label; }).join(" · ");
        var note = line.note ? "（备注：" + line.note + "）" : "";
        return '<li class="order-line">' +
          '<span class="order-line-name">' + esc(line.name) + ' × ' + line.qty + '</span>' +
          '<span class="order-line-mod">' + esc(mods) + esc(note) + '</span>' +
          '<span class="order-line-status" data-status="' + esc(line.status) + '">' +
          esc(LINE_STATUS[line.status] || line.status) + '</span>' +
          '</li>';
      }).join("");
      return '<article class="order-card" data-testid="order-card" data-order-id="' + esc(order.id) + '">' +
        '<header class="order-head">' +
        '<div><p class="eyebrow">' + (order.mode === "takeaway" ? "外带自取" : esc(order.tableLabel)) +
        ' · ' + esc(order.placedAtLabel) + '</p>' +
        '<h3 data-testid="order-id">' + esc(order.id) + '</h3></div>' +
        '<span class="order-status">' + esc(orderStatusText(order)) + '</span>' +
        '</header>' +
        '<ul class="order-lines">' + lines + '</ul>' +
        '<footer class="order-foot">' +
        '<span class="order-total">合计 <strong data-testid="order-total" data-cents="' + order.totalCents + '">' +
        format(order.totalCents) + '</strong>' +
        (order.member ? ' · 会员价' : '') +
        (order.appliedCouponName ? ' · ' + esc(order.appliedCouponName) : '') + '</span>' +
        '<button type="button" class="ghost-btn" data-testid="split-open" data-order-id="' + esc(order.id) + '" ' +
        'data-focus-key="split-open-' + esc(order.id) + '">分账</button>' +
        '</footer></article>';
    }).join("");
  }

  // ---------------------------------------------------------------------
  // Dish dialog
  // ---------------------------------------------------------------------
  function dishOptionHtml(item, groupId, group, option, index) {
    var inputType = group.kind === "single" ? "radio" : "checkbox";
    var checked = group.required && index === 0;
    var id = "mod-" + groupId + "-" + option.id;
    var delta = option.deltaCents ? '<span class="mod-delta">+' + format(option.deltaCents) + '</span>' : "";
    return '<label class="mod-option" for="' + esc(id) + '">' +
      '<input type="' + inputType + '" id="' + esc(id) + '" name="mod-' + esc(groupId) + '" ' +
      'value="' + esc(option.id) + '" data-testid="mod-' + esc(groupId) + '-' + esc(option.id) + '"' +
      (checked ? " checked" : "") + '>' +
      '<span class="mod-label">' + esc(option.label) + '</span>' + delta + '</label>';
  }

  function dishDialogHtml(item, state) {
    var availability = A.availability(item, state, minutes, menu);
    var tags = item.tags.map(function (tag) { return '<span class="tag">' + esc(tag) + '</span>'; }).join("");
    var allergens = item.allergens.length ? esc(item.allergens.join("、")) : "无";
    var groupsHtml = item.modifierGroups.map(function (groupId) {
      var group = menu.modifierGroups[groupId];
      if (!group) return "";
      return '<fieldset class="mod-group"><legend>' + esc(group.label) +
        (group.required ? '<span class="req">必选</span>' : '<span class="opt">可选</span>') + '</legend>' +
        '<div class="mod-options">' +
        group.options.map(function (option, index) {
          return dishOptionHtml(item, groupId, group, option, index);
        }).join("") +
        '</div></fieldset>';
    }).join("");

    return '<div class="dialog-head">' +
      '<div class="dish-dialog-title-wrap">' +
      '<img src="assets/icons/' + esc(item.icon) + '.svg" alt="" width="64" height="64">' +
      '<div><p class="eyebrow">' + esc(CATEGORY_BY_ID[item.category].name) + ' · ' +
      esc(item.course === "cold" ? "冷菜" : item.course === "drink" ? "饮品" : item.course === "staple" ? "主食/汤羹" : "热菜") +
      '</p><h2 class="dish-dialog-title">' + esc(item.name) + '</h2></div></div>' +
      '<button type="button" class="icon-btn" data-testid="dish-close" aria-label="关闭菜品详情">关闭</button>' +
      '</div>' +
      '<p class="dish-dialog-desc">' + esc(item.description) + '</p>' +
      '<p class="dish-dialog-meta"><span>过敏原：' + allergens + '</span>' + tags + '</p>' +
      groupsHtml +
      '<label class="note-label" for="dish-note">备注<span class="opt">可选</span></label>' +
      '<textarea id="dish-note" class="note-input" data-testid="dish-note" maxlength="80" rows="2" ' +
      'placeholder="口味、忌口等（最多 80 字）"></textarea>' +
      '<div class="dish-buy-row">' +
      '<div class="qty-stepper" role="group" aria-label="数量">' +
      '<button type="button" class="qty-btn" data-testid="dish-qty-dec" aria-label="减少数量">−</button>' +
      '<span class="qty-value" data-testid="dish-qty" aria-live="polite">1</span>' +
      '<button type="button" class="qty-btn" data-testid="dish-qty-inc" aria-label="增加数量">＋</button>' +
      '</div>' +
      '<div class="dish-price-box"><span class="dish-price-label">单价</span>' +
      '<strong data-testid="dish-unit" data-cents="0">¥0.00</strong>' +
      '<span class="dish-price-label">小计</span>' +
      '<strong data-testid="dish-total" data-cents="0">¥0.00</strong></div>' +
      '</div>' +
      '<p class="dish-stock" data-testid="dish-stock"></p>' +
      '<p class="form-error" data-testid="dish-error" role="alert" hidden></p>' +
      '<div class="dialog-actions">' +
      '<button type="button" class="primary-btn" data-testid="dish-add">加入购物车</button>' +
      '</div>';
  }

  function readDishSelection(item) {
    var selected = [];
    item.modifierGroups.forEach(function (groupId) {
      var inputs = el.dishBody.querySelectorAll('input[name="mod-' + groupId + '"]:checked');
      Array.prototype.forEach.call(inputs, function (input) {
        selected.push(groupId + ":" + input.value);
      });
    });
    return selected;
  }

  function readDishNote() {
    var input = el.dishBody.querySelector('[data-testid="dish-note"]');
    return input ? input.value : "";
  }

  function dishError(message) {
    var node = el.dishBody.querySelector('[data-testid="dish-error"]');
    if (!node) return;
    node.textContent = message || "";
    node.hidden = !message;
  }

  function updateDishDialog() {
    if (!dialogItemId) return;
    var item = ITEM_BY_ID[dialogItemId];
    if (!item) return;
    var selected = readDishSelection(item);
    var note = readDishNote();
    var maxAdd = maxAddFor(currentState, item, selected, note);
    if (dishQty > maxAdd) dishQty = Math.max(1, maxAdd);
    if (dishQty < 1) dishQty = 1;
    var priced;
    try {
      priced = P.unitPrice(item, selected, currentState.member, menu);
    } catch (err) {
      dishError("请补全必选规格");
      return;
    }
    var unit = priced.unitCents;
    var total = unit * dishQty;
    var unitNode = el.dishBody.querySelector('[data-testid="dish-unit"]');
    var totalNode = el.dishBody.querySelector('[data-testid="dish-total"]');
    var qtyNode = el.dishBody.querySelector('[data-testid="dish-qty"]');
    var stockNode = el.dishBody.querySelector('[data-testid="dish-stock"]');
    var addNode = el.dishBody.querySelector('[data-testid="dish-add"]');
    var decNode = el.dishBody.querySelector('[data-testid="dish-qty-dec"]');
    var incNode = el.dishBody.querySelector('[data-testid="dish-qty-inc"]');
    var remaining = currentState.stock[item.id] == null ? item.stock : currentState.stock[item.id];
    if (unitNode) {
      unitNode.setAttribute("data-cents", String(unit));
      unitNode.textContent = format(unit);
    }
    if (totalNode) {
      totalNode.setAttribute("data-cents", String(total));
      totalNode.textContent = format(total);
    }
    if (qtyNode) qtyNode.textContent = String(dishQty);
    if (stockNode) {
      stockNode.textContent = "本批剩余 " + remaining + " 份" +
        (maxAdd > 0 ? " · 本次最多可加 " + maxAdd + " 份" : " · 已达上限（购物车已占或单份上限）");
    }
    if (addNode) {
      addNode.disabled = maxAdd < 1;
      addNode.textContent = maxAdd < 1 ? "已达上限" : "加入购物车 · " + format(total);
    }
    if (decNode) decNode.disabled = dishQty <= 1;
    if (incNode) incNode.disabled = dishQty >= maxAdd;
    dishError("");
  }

  function openDish(itemId) {
    var item = ITEM_BY_ID[itemId];
    if (!item) return;
    var availability = A.availability(item, currentState, minutes, menu);
    if (!availability.available) {
      toast(availability.label + "，暂时不能点这道菜。");
      return;
    }
    dialogItemId = itemId;
    dishQty = 1;
    el.dishBody.innerHTML = dishDialogHtml(item, currentState);
    var selected = readDishSelection(item);
    var initialMax = maxAddFor(currentState, item, selected, "");
    if (initialMax < 1) dishQty = 1;
    updateDishDialog();
    if (!el.dishDialog.open) {
      el.dishDialog.showModal();
      var closeButton = el.dishBody.querySelector('[data-testid="dish-close"]');
      if (closeButton) closeButton.focus();
    }
  }

  function closeDish() {
    if (el.dishDialog.open) el.dishDialog.close();
  }

  function addFromDialog() {
    if (!dialogItemId) return;
    var item = ITEM_BY_ID[dialogItemId];
    var selected = readDishSelection(item);
    var note = readDishNote().trim().slice(0, 80);
    var normalized = P.normalizeModifiers(item, selected, menu);
    if (!normalized.ok) {
      dishError("请选择完整的必选规格");
      return;
    }
    var qty = dishQty;
    var fail = null;
    var next = transact(function (state) {
      var availability = A.availability(item, state, minutes, menu);
      if (!availability.available) {
        fail = availability.label + "，暂时不能点这道菜。";
        return false;
      }
      var key = P.modifierKey(item.id, normalized.modifierIds, note);
      var existing = null;
      var existingQty = 0;
      var totalQty = 0;
      state.cart.forEach(function (line) {
        if (line.itemId !== item.id) return;
        totalQty += line.qty;
        if (P.modifierKey(line.itemId, line.modifierIds, line.note) === key) {
          existing = line;
          existingQty += line.qty;
        }
      });
      if (existingQty + qty > item.maxQty) {
        fail = "每份最多 " + item.maxQty + " 份。";
        return false;
      }
      var remaining = state.stock[item.id] == null ? item.stock : state.stock[item.id];
      if (totalQty + qty > remaining) {
        fail = "本批仅剩 " + remaining + " 份。";
        return false;
      }
      if (existing) {
        existing.qty += qty;
      } else {
        state.cart.push({ itemId: item.id, modifierIds: normalized.modifierIds, note: note, qty: qty });
      }
      return true;
    });
    if (!next) {
      dishError(fail || "暂时无法加入购物车。");
      return;
    }
    var itemId = item.id;
    closeDish();
    toast("已加入购物车");
    var card = document.querySelector('[data-testid="dish-' + itemId + '"]');
    if (card && !card.disabled) {
      try { card.focus({ preventScroll: true }); } catch (err) { card.focus(); }
    }
  }

  // ---------------------------------------------------------------------
  // Cart dialog
  // ---------------------------------------------------------------------
  function couponReasonText(coupon, status) {
    if (!status || status.eligible) return "";
    if (status.reason === "min_spend") {
      return "差 " + format(status.shortfallCents) + " 可用";
    }
    if (status.reason === "member_only") return "仅会员";
    if (status.reason === "window") {
      var labels = (coupon.windows || []).map(function (id) {
        return menu.windows[id] ? menu.windows[id].label : id;
      });
      return "仅" + labels.join("/");
    }
    return "不可用";
  }

  function couponOptionHtml(coupon, state, priced) {
    var status = P.couponStatus(coupon, {
      itemSubtotal: priced.itemSubtotal,
      member: state.member,
      windowNow: windowNow,
    });
    var detail = "";
    if (coupon.type === "fixed") {
      detail = "减 " + format(coupon.valueCents);
    } else {
      detail = "优惠 " + coupon.percentOff + "%，封顶 " + format(coupon.capCents);
    }
    var label = coupon.name + "（" + detail + "，满 " + format(coupon.minSpendCents) +
      (status.eligible ? "）" : "，" + couponReasonText(coupon, status) + "）");
    return '<option value="' + esc(coupon.id) + '"' +
      (state.couponId === coupon.id ? " selected" : "") +
      (status.eligible ? "" : " disabled") + '>' + esc(label) + '</option>';
  }

  function cartLineProblem(item, line, state) {
    var availability = A.availability(item, state, minutes, menu);
    if (!availability.available) return availability.label;
    if (line.qty > item.maxQty) return "超过单份上限";
    var totalQty = cartQtyOf(state, item.id);
    var remaining = state.stock[item.id] == null ? item.stock : state.stock[item.id];
    if (totalQty > remaining) return "库存不足";
    return "";
  }

  function cartLineHtml(item, line, index, state, priced) {
    var problem = cartLineProblem(item, line, state);
    var remaining = state.stock[item.id] == null ? item.stock : state.stock[item.id];
    var canInc = !problem && line.qty < item.maxQty && cartQtyOf(state, item.id) < remaining;
    var canDec = line.qty > 1;
    var mods = (priced.modifiers || []).map(function (m) { return m.label; }).join(" · ");
    var note = line.note ? " · 备注：" + line.note : "";
    var unit = priced.unitCents;
    return '<div class="cart-line' + (problem ? " is-invalid" : "") + '" data-testid="cart-line" ' +
      'data-item-id="' + esc(item.id) + '" data-line-index="' + index + '" data-valid="' + (problem ? "false" : "true") + '">' +
      '<img src="assets/icons/' + esc(item.icon) + '.svg" alt="" width="52" height="52">' +
      '<div class="cart-line-main"><p class="cart-line-name">' + esc(item.name) + '</p>' +
      '<p class="cart-line-mod">' + esc(mods) + esc(note) + '</p>' +
      (problem ? '<p class="cart-line-problem" data-testid="line-problem">' + esc(problem) + '，请移除</p>' : '') +
      '</div>' +
      '<div class="qty-stepper qty-small" role="group" aria-label="' + esc(item.name) + '数量">' +
      '<button type="button" class="qty-btn" data-testid="line-dec" data-focus-key="line-dec-' + index + '" ' +
      'data-line-index="' + index + '" aria-label="减少' + esc(item.name) + '数量"' + (canDec ? "" : " disabled") + '>−</button>' +
      '<span class="qty-value" data-testid="line-qty">' + line.qty + '</span>' +
      '<button type="button" class="qty-btn" data-testid="line-inc" data-focus-key="line-inc-' + index + '" ' +
      'data-line-index="' + index + '" aria-label="增加' + esc(item.name) + '数量"' + (canInc ? "" : " disabled") + '>＋</button>' +
      '</div>' +
      '<div class="cart-line-side"><span class="cart-line-total" data-testid="line-total" data-cents="' +
      (unit * line.qty) + '">' + format(unit * line.qty) + '</span>' +
      '<button type="button" class="text-btn" data-testid="line-remove" data-focus-key="line-remove-' + index + '" ' +
      'data-line-index="' + index + '">移除</button></div></div>';
  }

  function renderCart(state) {
    var priced = priceFor(state);
    var hasInvalid = false;
    var linesHtml = state.cart.map(function (line, index) {
      var item = ITEM_BY_ID[line.itemId];
      var pricedLine = null;
      try {
        var selected = P.normalizeModifiers(item, line.modifierIds, menu);
        pricedLine = P.unitPrice(item, selected.modifierIds, state.member, menu);
      } catch (err) {
        pricedLine = { unitCents: item.priceCents, modifiers: [] };
      }
      if (cartLineProblem(item, line, state)) hasInvalid = true;
      return cartLineHtml(item, line, index, state, pricedLine);
    }).join("");

    var couponOptions = '<option value="">不使用优惠券</option>' + promotions.coupons.map(function (coupon) {
      return couponOptionHtml(coupon, state, priced);
    }).join("");

    var applicable = state.couponId ? COUPON_BY_ID[state.couponId] : null;
    var hint = "";
    if (applicable) {
      hint = "已选：" + applicable.name + "（" +
        (applicable.type === "fixed"
          ? "减 " + format(applicable.valueCents)
          : "优惠 " + applicable.percentOff + "%，封顶 " + format(applicable.capCents)) +
        "，满 " + format(applicable.minSpendCents) + " 可用）";
    } else {
      hint = "满减自动生效；每单可用 1 张券。";
    }
    var submitDisabled = state.cart.length === 0 || hasInvalid;
    var warn = hasInvalid ? "购物车里有失效菜品，移除后才能提交。" : "";
    if (state.cart.length === 0) {
      linesHtml = '<div class="empty-state">购物车还是空的，去菜单挑几道菜吧。</div>';
    }

    el.cartBody.innerHTML = '<div class="dialog-head">' +
      '<div><p class="eyebrow">结算 · ' + (state.mode === "takeaway" ? "外带自取" : esc(table.id + " · " + table.label)) + '</p>' +
      '<h2>购物车</h2></div>' +
      '<button type="button" class="icon-btn" data-testid="cart-close" data-focus-key="cart-close" ' +
      'aria-label="关闭购物车">关闭</button></div>' +
      '<div data-testid="cart-lines">' + linesHtml + '</div>' +
      '<div class="coupon-row"><label for="coupon-select">优惠券</label>' +
      '<select id="coupon-select" data-testid="coupon-select" data-focus-key="coupon-select">' + couponOptions + '</select></div>' +
      '<p class="coupon-hint" data-testid="coupon-hint">' + esc(hint) + '</p>' +
      '<dl class="breakdown" aria-label="费用明细">' +
      '<div><dt>商品小计</dt><dd data-testid="sum-item" data-cents="' + priced.itemSubtotal + '">' + format(priced.itemSubtotal) + '</dd></div>' +
      '<div><dt>满减</dt><dd data-testid="sum-full" data-cents="' + priced.fullReduction + '">-' + format(priced.fullReduction) + '</dd></div>' +
      '<div><dt>优惠券</dt><dd data-testid="sum-coupon" data-cents="' + priced.couponDiscount + '">-' + format(priced.couponDiscount) + '</dd></div>' +
      '<div><dt>服务费（堂食 ' + promotions.serviceChargePercent + '%）</dt><dd data-testid="sum-service" data-cents="' +
      priced.serviceCharge + '">' + format(priced.serviceCharge) + '</dd></div>' +
      '<div><dt>打包费（外带 ' + format(promotions.packagingFeeCents) + '/份）</dt><dd data-testid="sum-packaging" data-cents="' +
      priced.packagingFee + '">' + format(priced.packagingFee) + '</dd></div>' +
      '<div class="total-row"><dt>合计</dt><dd data-testid="sum-total" data-cents="' + priced.total + '">' + format(priced.total) + '</dd></div>' +
      '</dl>' +
      '<p class="cart-warn" data-testid="cart-warn" role="status">' + esc(warn) + '</p>' +
      '<div class="dialog-actions"><button type="button" class="primary-btn" data-testid="submit-order" ' +
      'data-focus-key="submit-order"' + (submitDisabled ? " disabled" : "") + '>提交订单</button></div>';
  }

  function changeLineQty(index, delta) {
    var fail = null;
    var next = transact(function (state) {
      var line = state.cart[index];
      if (!line) return false;
      var item = ITEM_BY_ID[line.itemId];
      var newQty = line.qty + delta;
      if (newQty < 1) return false;
      if (newQty > item.maxQty) {
        fail = "每份最多 " + item.maxQty + " 份。";
        return false;
      }
      var totalQty = cartQtyOf(state, item.id) + delta;
      var remaining = state.stock[item.id] == null ? item.stock : state.stock[item.id];
      if (totalQty > remaining) {
        fail = "本批仅剩 " + remaining + " 份。";
        return false;
      }
      line.qty = newQty;
      return true;
    });
    if (!next && fail) toast(fail);
  }

  function removeLine(index) {
    var next = transact(function (state) {
      if (!state.cart[index]) return false;
      state.cart.splice(index, 1);
      return true;
    });
    if (next && el.cartDialog.open) {
      var hasInvalid = next.cart.some(function (line) {
        var item = ITEM_BY_ID[line.itemId];
        return !!cartLineProblem(item, line, next);
      });
      if (hasInvalid || next.cart.length === 0) {
        var closeBtn = el.cartBody.querySelector('[data-testid="cart-close"]');
        if (closeBtn) closeBtn.focus();
      }
    }
  }

  // ---------------------------------------------------------------------
  // Submit
  // ---------------------------------------------------------------------
  function showSuccess(order) {
    el.successBanner.hidden = false;
    el.successBanner.innerHTML = "下单成功 · <strong data-testid=\"order-success-id\">" + esc(order.id) +
      "</strong> · 合计 " + format(order.totalCents) + " · 后厨已收到";
  }

  function submitOrder() {
    if (submitting || Date.now() < submitCooldownUntil) return;
    submitting = true;
    var fail = null;
    var success = null;
    var existingOrder = null;

    var next = store.update(function (state) {
      pruneCoupon(state);
      if (state.cart.length === 0) {
        fail = "购物车为空。";
        return false;
      }
      if (!state.cartRequestId) {
        state.requestSeq = (state.requestSeq || 0) + 1;
        state.cartRequestId = "req-" + state.requestSeq;
      }
      state.orders.forEach(function (order) {
        if (order.requestId === state.cartRequestId) existingOrder = order;
      });
      if (existingOrder) {
        success = existingOrder;
        return false;
      }

      var totalsByItem = {};
      var invalidReason = null;
      state.cart.forEach(function (line) {
        var item = ITEM_BY_ID[line.itemId];
        if (!item) { invalidReason = "菜品不存在。"; return; }
        var availability = A.availability(item, state, minutes, menu);
        if (!availability.available) { invalidReason = item.name + "：" + availability.label; return; }
        if (line.qty > item.maxQty) { invalidReason = item.name + "：超过单份上限。"; return; }
        var normalized = P.normalizeModifiers(item, line.modifierIds, menu);
        if (!normalized.ok) { invalidReason = item.name + "：规格无效。"; return; }
        totalsByItem[line.itemId] = (totalsByItem[line.itemId] || 0) + line.qty;
      });
      if (!invalidReason) {
        Object.keys(totalsByItem).forEach(function (itemId) {
          if (invalidReason) return;
          var item = ITEM_BY_ID[itemId];
          var remaining = state.stock[itemId] == null ? item.stock : state.stock[itemId];
          if (totalsByItem[itemId] > remaining) {
            invalidReason = item.name + "：本批仅剩 " + remaining + " 份。";
          }
        });
      }
      if (invalidReason) {
        fail = invalidReason;
        return false;
      }

      var priced = priceFor(state);
      var nextSeq = state.seq + 1;
      var orderId = (state.mode === "takeaway" ? "OUT" : table.id) + "-" + String(nextSeq).padStart(4, "0");
      var orderLines = priced.lines.map(function (line, index) {
        return {
          lineId: orderId + "-L" + (index + 1),
          itemId: line.itemId,
          name: line.name,
          qty: line.qty,
          unitCents: line.unitCents,
          lineTotalCents: line.lineTotalCents,
          modifiers: line.modifiers,
          modifierIds: line.modifierIds,
          note: line.note,
          course: line.course,
          status: (line.course === "cold" || line.course === "drink") ? "queued" : "waiting",
        };
      });

      var order = {
        id: orderId,
        seq: nextSeq,
        requestId: state.cartRequestId,
        table: state.mode === "takeaway" ? "OUT" : table.id,
        tableLabel: state.mode === "takeaway" ? "外带自取" : table.id + " · " + table.label,
        mode: state.mode,
        member: state.member,
        placedAtMinutes: minutes,
        placedAtLabel: fmtTime(minutes),
        lines: orderLines,
        itemSubtotal: priced.itemSubtotal,
        fullReduction: priced.fullReduction,
        afterFull: priced.afterFull,
        couponId: priced.appliedCouponId,
        couponName: priced.appliedCouponName,
        couponDiscount: priced.couponDiscount,
        afterCoupon: priced.afterCoupon,
        serviceCharge: priced.serviceCharge,
        packagingFee: priced.packagingFee,
        totalCents: priced.total,
        totalQuantity: priced.totalQuantity,
      };

      Object.keys(totalsByItem).forEach(function (itemId) {
        var remaining = state.stock[itemId] == null ? ITEM_BY_ID[itemId].stock : state.stock[itemId];
        state.stock[itemId] = Math.max(0, remaining - totalsByItem[itemId]);
      });
      state.orders.push(order);
      state.seq = nextSeq;
      state.cart = [];
      state.couponId = null;
      state.cartRequestId = null;
      success = order;
      return true;
    });

    submitting = false;
    if (success) {
      submitCooldownUntil = Date.now() + 600;
      successOrder = success;
      if (el.cartDialog.open) el.cartDialog.close();
      renderAll(next || store.getState());
      showSuccess(success);
      toast("下单成功，后厨已收到。");
    } else if (fail) {
      toast(fail);
      renderAll(store.getState());
    }
  }

  // ---------------------------------------------------------------------
  // Split dialog
  // ---------------------------------------------------------------------
  function fillSplitDialog(state) {
    var order = null;
    state.orders.forEach(function (entry) {
      if (entry.id === splitOrderId) order = entry;
    });
    if (!order) {
      el.splitBody.innerHTML = '<div class="dialog-head"><h2>分账</h2>' +
        '<button type="button" class="icon-btn" data-testid="split-close">关闭</button></div>' +
        '<p>订单不存在。</p>';
      return;
    }
    var minN = restaurant.splitMin || 2;
    var maxN = restaurant.splitMax || 6;
    if (splitN < minN) splitN = minN;
    if (splitN > maxN) splitN = maxN;
    var shares = P.splitBill(order.totalCents, splitN);
    var options = "";
    for (var n = minN; n <= maxN; n += 1) {
      options += '<option value="' + n + '"' + (n === splitN ? " selected" : "") + '>' + n + ' 人</option>';
    }
    var rows = shares.map(function (cents, index) {
      return '<tr data-testid="split-row" data-cents="' + cents + '"><th scope="row">第 ' + (index + 1) +
        ' 位</th><td>' + format(cents) + '</td></tr>';
    }).join("");
    var sum = shares.reduce(function (total, n) { return total + n; }, 0);
    el.splitBody.innerHTML = '<div class="dialog-head">' +
      '<div><p class="eyebrow">订单 ' + esc(order.id) + '</p><h2>分账</h2></div>' +
      '<button type="button" class="icon-btn" data-testid="split-close" data-focus-key="split-close" ' +
      'aria-label="关闭分账">关闭</button></div>' +
      '<label class="note-label" for="split-count">分账人数</label>' +
      '<select id="split-count" data-testid="split-count" data-focus-key="split-count">' + options + '</select>' +
      '<table class="split-table"><caption>每位应付</caption><tbody>' + rows + '</tbody></table>' +
      '<p class="split-sum">订单合计 <strong>' + format(order.totalCents) + '</strong> · 分账合计 ' +
      '<strong data-testid="split-total" data-cents="' + sum + '">' + format(sum) + '</strong></p>' +
      '<p class="fineprint">等额分摊，除不尽的 1 分由前几位承担；合计始终等于订单合计。</p>';
  }

  function openSplit(orderId) {
    var found = false;
    currentState.orders.forEach(function (order) {
      if (order.id === orderId) found = true;
    });
    if (!found) {
      toast("订单不存在。");
      return;
    }
    splitOrderId = orderId;
    splitN = restaurant.splitMin || 2;
    fillSplitDialog(currentState);
    if (!el.splitDialog.open) {
      el.splitDialog.showModal();
      var countSelect = el.splitBody.querySelector('[data-testid="split-count"]');
      if (countSelect) countSelect.focus();
    }
  }

  // ---------------------------------------------------------------------
  // Events
  // ---------------------------------------------------------------------
  function initCategories() {
    var html = '<button type="button" class="cat-chip" data-testid="cat-all" data-cat="all" aria-pressed="true">全部</button>';
    menu.categories.forEach(function (category) {
      html += '<button type="button" class="cat-chip" data-testid="cat-' + esc(category.id) + '" data-cat="' +
        esc(category.id) + '" aria-pressed="false">' + esc(category.name) + '</button>';
    });
    el.cats.innerHTML = html;
  }

  el.cats.addEventListener("click", function (event) {
    var chip = event.target.closest ? event.target.closest(".cat-chip") : null;
    if (!chip) return;
    activeCategory = chip.getAttribute("data-cat") || "all";
    renderAll(currentState);
  });

  el.search.addEventListener("input", function () {
    query = el.search.value;
    renderMenu(currentState);
    renderCategories();
  });

  el.memberToggle.addEventListener("change", function () {
    transact(function (state) {
      state.member = el.memberToggle.checked;
      return true;
    });
  });

  el.modeDine.addEventListener("click", function () {
    transact(function (state) {
      state.mode = "dine_in";
      return true;
    });
  });

  el.modeTakeaway.addEventListener("click", function () {
    transact(function (state) {
      state.mode = "takeaway";
      return true;
    });
  });

  el.resetData.addEventListener("click", function () {
    successOrder = null;
    el.successBanner.hidden = true;
    activeCategory = "all";
    query = "";
    el.search.value = "";
    if (el.cartDialog.open) el.cartDialog.close();
    if (el.dishDialog.open) el.dishDialog.close();
    if (el.splitDialog.open) el.splitDialog.close();
    dialogItemId = null;
    store.reset();
    renderAll(store.getState());
    toast("已重置演示数据。");
  });

  el.cartOpen.addEventListener("click", function () {
    renderCart(currentState);
    if (!el.cartDialog.open) {
      el.cartDialog.showModal();
      var closeButton = el.cartBody.querySelector('[data-testid="cart-close"]');
      if (closeButton) closeButton.focus();
    }
  });

  el.menuBody.addEventListener("click", function (event) {
    var card = event.target.closest ? event.target.closest('[data-testid^="dish-"]') : null;
    if (!card || card.disabled) return;
    openDish(card.getAttribute("data-item-id"));
  });

  el.ordersList.addEventListener("click", function (event) {
    var button = event.target.closest ? event.target.closest('[data-testid="split-open"]') : null;
    if (!button) return;
    openSplit(button.getAttribute("data-order-id"));
  });

  // Dish dialog delegation
  el.dishDialog.addEventListener("click", function (event) {
    if (event.target.closest('[data-testid="dish-close"]')) {
      closeDish();
      return;
    }
    if (event.target.closest('[data-testid="dish-qty-dec"]')) {
      if (dishQty > 1) { dishQty -= 1; updateDishDialog(); }
      return;
    }
    if (event.target.closest('[data-testid="dish-qty-inc"]')) {
      dishQty += 1;
      updateDishDialog();
      return;
    }
    if (event.target.closest('[data-testid="dish-add"]')) {
      addFromDialog();
    }
  });

  el.dishDialog.addEventListener("change", function () {
    updateDishDialog();
  });

  el.dishDialog.addEventListener("input", function (event) {
    if (event.target && event.target.getAttribute && event.target.getAttribute("data-testid") === "dish-note") {
      updateDishDialog();
    }
  });

  el.dishDialog.addEventListener("close", function () {
    dialogItemId = null;
  });

  // Cart dialog delegation
  el.cartDialog.addEventListener("click", function (event) {
    if (event.target.closest('[data-testid="cart-close"]')) {
      el.cartDialog.close();
      return;
    }
    var inc = event.target.closest('[data-testid="line-inc"]');
    if (inc) { changeLineQty(Number(inc.getAttribute("data-line-index")), 1); return; }
    var dec = event.target.closest('[data-testid="line-dec"]');
    if (dec) { changeLineQty(Number(dec.getAttribute("data-line-index")), -1); return; }
    var remove = event.target.closest('[data-testid="line-remove"]');
    if (remove) { removeLine(Number(remove.getAttribute("data-line-index"))); return; }
    if (event.target.closest('[data-testid="submit-order"]')) submitOrder();
  });

  el.cartDialog.addEventListener("change", function (event) {
    if (event.target && event.target.getAttribute("data-testid") === "coupon-select") {
      var value = event.target.value || null;
      transact(function (state) {
        state.couponId = value;
        return true;
      });
    }
  });

  // Split dialog delegation
  el.splitDialog.addEventListener("click", function (event) {
    if (event.target.closest('[data-testid="split-close"]')) el.splitDialog.close();
  });

  el.splitDialog.addEventListener("change", function (event) {
    if (event.target && event.target.getAttribute("data-testid") === "split-count") {
      splitN = Number(event.target.value);
      fillSplitDialog(store.getState());
      var select = el.splitBody.querySelector('[data-testid="split-count"]');
      if (select) select.focus();
    }
  });

  el.splitDialog.addEventListener("close", function () {
    splitOrderId = null;
  });

  // ---------------------------------------------------------------------
  // Boot
  // ---------------------------------------------------------------------
  initCategories();
  // Normalize a possibly stale coupon on boot (clock/member may have changed).
  store.update(function (state) {
    var before = state.couponId;
    pruneCoupon(state);
    return before !== state.couponId;
  });
  store.subscribe(function (snapshot) {
    renderAll(snapshot);
  });
  renderAll(store.getState());
  if (!fixedClock) {
    window.setInterval(refreshClock, 30000);
  }
})();
