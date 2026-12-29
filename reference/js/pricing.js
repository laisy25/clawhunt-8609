/* 巷口小馆 · pricing.js
 * Pure, integer-cent pricing rules for the reference implementation.
 * No DOM, no storage, no network. The same file is loaded by the browser
 * (window.SHDCPricing) and by Node (module.exports) for cross-language checks.
 */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.SHDCPricing = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function isInt(n) {
    return typeof n === "number" && Number.isInteger(n);
  }

  /** Half-up rounding of amountCents * percent / 100, in integer cents. */
  function halfUpPercent(amountCents, percent) {
    if (!isInt(amountCents) || !isInt(percent)) {
      throw new TypeError("halfUpPercent expects integers");
    }
    if (amountCents < 0) {
      throw new RangeError("halfUpPercent expects a non-negative amount");
    }
    return Math.floor((amountCents * percent + 50) / 100);
  }

  function formatYuan(cents) {
    if (!isInt(cents)) {
      throw new TypeError("formatYuan expects integer cents");
    }
    var sign = cents < 0 ? "-" : "";
    var abs = Math.abs(cents);
    var yuan = Math.floor(abs / 100);
    var fen = String(abs % 100).padStart(2, "0");
    return sign + "¥" + yuan + "." + fen;
  }

  function itemById(menu, itemId) {
    var items = menu && Array.isArray(menu.items) ? menu.items : [];
    for (var i = 0; i < items.length; i += 1) {
      if (items[i].id === itemId) return items[i];
    }
    throw new Error("unknown item: " + itemId);
  }

  function groupById(menu, groupId) {
    var groups = menu && menu.modifierGroups ? menu.modifierGroups : {};
    return groups[groupId] || null;
  }

  function optionById(group, optionId) {
    var opts = group && Array.isArray(group.options) ? group.options : [];
    for (var i = 0; i < opts.length; i += 1) {
      if (opts[i].id === optionId) return opts[i];
    }
    return null;
  }

  /** Parse "group:option" strings, validate against an item, and normalize order. */
  function normalizeModifiers(item, selected, menu) {
    var raw = Array.isArray(selected) ? selected : [];
    var allowedGroups = Array.isArray(item.modifierGroups) ? item.modifierGroups : [];
    var errors = [];
    var seenByGroup = {};
    var seenRaw = {};

    raw.forEach(function (value) {
      if (typeof value !== "string" || value.indexOf(":") < 0) {
        errors.push({ code: "wrong_format", value: value });
        return;
      }
      if (seenRaw[value]) return;
      seenRaw[value] = true;
      var splitAt = value.indexOf(":");
      var groupId = value.slice(0, splitAt);
      var optionId = value.slice(splitAt + 1);
      if (allowedGroups.indexOf(groupId) < 0) {
        errors.push({ code: "group_not_allowed", groupId: groupId, optionId: optionId });
        return;
      }
      var group = groupById(menu, groupId);
      if (!group) {
        errors.push({ code: "unknown_group", groupId: groupId });
        return;
      }
      var option = optionById(group, optionId);
      if (!option) {
        errors.push({ code: "unknown_option", groupId: groupId, optionId: optionId });
        return;
      }
      if (!seenByGroup[groupId]) seenByGroup[groupId] = [];
      seenByGroup[groupId].push({ groupId: groupId, optionId: optionId, group: group, option: option });
    });

    var resolved = [];
    var deltaCents = 0;
    var orderedGroups = allowedGroups.slice();
    // Keep item-declared group order stable; append any extra allowed group once.
    var extra = Object.keys(seenByGroup).filter(function (g) {
      return orderedGroups.indexOf(g) < 0;
    });
    orderedGroups = orderedGroups.concat(extra.sort());

    orderedGroups.forEach(function (groupId) {
      var group = groupById(menu, groupId);
      if (!group) return;
      var picked = seenByGroup[groupId] || [];
      if (group.required) {
        if (picked.length === 0) {
          errors.push({ code: "missing_required", groupId: groupId });
          return;
        }
        if (group.kind === "single" && picked.length > 1) {
          errors.push({ code: "too_many", groupId: groupId });
          return;
        }
      }
      if (group.kind !== "single" && group.kind !== "multiple") {
        errors.push({ code: "unknown_kind", groupId: groupId });
        return;
      }
      picked.sort(function (a, b) {
        return group.options.indexOf(a.option) - group.options.indexOf(b.option);
      });
      picked.forEach(function (entry) {
        resolved.push({
          groupId: entry.groupId,
          optionId: entry.optionId,
          groupLabel: entry.group.label,
          label: entry.option.label,
          deltaCents: entry.option.deltaCents,
        });
        deltaCents += entry.option.deltaCents;
      });
    });

    return {
      ok: errors.length === 0,
      errors: errors,
      modifiers: resolved,
      modifierIds: resolved.map(function (m) { return m.groupId + ":" + m.optionId; }),
      deltaCents: deltaCents,
    };
  }

  function requireModifiers(item, selected, menu) {
    var normalized = normalizeModifiers(item, selected, menu);
    if (!normalized.ok) {
      var err = new Error("invalid modifiers for " + item.id + ": " +
        normalized.errors.map(function (e) { return e.code; }).join(","));
      err.code = "invalid_modifiers";
      err.details = normalized.errors;
      throw err;
    }
    return normalized;
  }

  function unitPrice(item, selected, member, menu) {
    var normalized = requireModifiers(item, selected, menu);
    var baseCents = member && item.memberPriceCents !== null && item.memberPriceCents !== undefined
      ? item.memberPriceCents
      : item.priceCents;
    return {
      baseCents: baseCents,
      modifierDeltaCents: normalized.deltaCents,
      unitCents: baseCents + normalized.deltaCents,
      modifiers: normalized.modifiers,
      modifierIds: normalized.modifierIds,
    };
  }

  function normalizeNote(note) {
    return typeof note === "string" ? note.trim().slice(0, 80) : "";
  }

  /** Stable cart-line key: item + sorted modifier ids + harmless note. */
  function modifierKey(itemId, selected, note) {
    var ids = Array.isArray(selected) ? selected.filter(function (v) {
      return typeof v === "string";
    }) : [];
    ids = Array.from(new Set(ids)).sort();
    return itemId + "|" + ids.join(",") + "|" + normalizeNote(note);
  }

  function couponById(promotions, couponId) {
    var coupons = promotions && Array.isArray(promotions.coupons) ? promotions.coupons : [];
    for (var i = 0; i < coupons.length; i += 1) {
      if (coupons[i].id === couponId) return coupons[i];
    }
    return null;
  }

  /**
   * Whether a coupon may be used for this cart. Eligibility uses itemSubtotal
   * (after member/modifier pricing, before full-reduction), then member status,
   * then the service window. Percent coupons are applied after full-reduction.
   */
  function couponStatus(coupon, input) {
    if (!coupon) return { eligible: false, reason: "unknown" };
    var subtotal = input.itemSubtotal;
    var member = !!input.member;
    var windowNow = input.windowNow || null;
    if (subtotal < coupon.minSpendCents) {
      return { eligible: false, reason: "min_spend", shortfallCents: coupon.minSpendCents - subtotal };
    }
    if (coupon.memberOnly && !member) {
      return { eligible: false, reason: "member_only" };
    }
    if (Array.isArray(coupon.windows)) {
      if (!windowNow || coupon.windows.indexOf(windowNow) < 0) {
        return { eligible: false, reason: "window" };
      }
    }
    return { eligible: true, reason: null };
  }

  function couponDiscount(coupon, afterFull, eligible) {
    if (!coupon || !eligible || afterFull <= 0) return 0;
    if (coupon.type === "fixed") {
      return Math.min(coupon.valueCents, afterFull);
    }
    if (coupon.type === "percent") {
      return Math.min(coupon.capCents, halfUpPercent(afterFull, coupon.percentOff), afterFull);
    }
    throw new Error("unknown coupon type: " + coupon.type);
  }

  function fullReductionFor(subtotal, promotions) {
    var tiers = promotions && promotions.fullReduction && Array.isArray(promotions.fullReduction.tiers)
      ? promotions.fullReduction.tiers
      : [];
    var sorted = tiers.slice().sort(function (a, b) {
      return a.thresholdCents - b.thresholdCents;
    });
    var chosen = null;
    sorted.forEach(function (tier) {
      if (subtotal >= tier.thresholdCents) chosen = tier;
    });
    return chosen ? chosen.reduceCents : 0;
  }

  /**
   * Compute all money values for a cart. All arithmetic uses integer cents.
   * Order: item (member + modifiers) -> full reduction (highest tier) ->
   * coupon (fixed or percent with cap) -> service charge (dine-in) or
   * packaging fee (takeaway, per item) -> total.
   */
  function priceCart(input) {
    var linesIn = input && Array.isArray(input.lines) ? input.lines : [];
    var menu = input.menu;
    var promotions = input.promotions;
    var member = !!input.member;
    var mode = input.mode || "dine_in";
    if (mode !== "dine_in" && mode !== "takeaway") {
      throw new Error("unknown mode: " + mode);
    }
    if (!menu || !promotions) throw new Error("priceCart requires menu and promotions");

    var lines = linesIn.map(function (line) {
      var item = itemById(menu, line.itemId);
      var qty = line.qty;
      if (!isInt(qty) || qty <= 0) {
        throw new Error("qty must be a positive integer for " + line.itemId);
      }
      var priced = unitPrice(item, line.modifierIds || [], member, menu);
      return {
        itemId: item.id,
        name: item.name,
        category: item.category,
        course: item.course,
        qty: qty,
        baseCents: priced.baseCents,
        modifierDeltaCents: priced.modifierDeltaCents,
        unitCents: priced.unitCents,
        lineTotalCents: priced.unitCents * qty,
        modifiers: priced.modifiers,
        modifierIds: priced.modifierIds,
        note: normalizeNote(line.note),
      };
    });

    var totalQuantity = 0;
    var itemSubtotal = 0;
    lines.forEach(function (line) {
      totalQuantity += line.qty;
      itemSubtotal += line.lineTotalCents;
    });

    var fullReduction = fullReductionFor(itemSubtotal, promotions);
    var afterFull = itemSubtotal - fullReduction;

    var coupon = input.couponId ? couponById(promotions, input.couponId) : null;
    var status = coupon
      ? couponStatus(coupon, { itemSubtotal: itemSubtotal, member: member, windowNow: input.windowNow })
      : { eligible: false, reason: null };
    var couponEligible = !!(coupon && status.eligible);
    var discount = couponEligible ? couponDiscount(coupon, afterFull, true) : 0;
    var appliedCouponId = couponEligible ? coupon.id : null;

    var afterCoupon = afterFull - discount;
    var serviceCharge = mode === "dine_in"
      ? halfUpPercent(afterCoupon, promotions.serviceChargePercent || 0)
      : 0;
    var packagingFee = mode === "takeaway"
      ? (promotions.packagingFeeCents || 0) * totalQuantity
      : 0;
    var total = afterCoupon + serviceCharge + packagingFee;

    return {
      lines: lines,
      member: member,
      mode: mode,
      windowNow: input.windowNow || null,
      totalQuantity: totalQuantity,
      itemSubtotal: itemSubtotal,
      fullReduction: fullReduction,
      afterFull: afterFull,
      couponId: input.couponId || null,
      couponEligible: couponEligible,
      couponReason: status.reason,
      couponShortfallCents: status.shortfallCents || 0,
      couponDiscount: discount,
      appliedCouponId: appliedCouponId,
      appliedCouponName: couponEligible ? coupon.name : null,
      afterCoupon: afterCoupon,
      serviceCharge: serviceCharge,
      packagingFee: packagingFee,
      total: total,
    };
  }

  /** Equal split; the first total % n payers pay one extra cent. */
  function splitBill(total, n) {
    if (!isInt(total) || total < 0) throw new RangeError("total must be a non-negative integer");
    if (!isInt(n) || n < 1) throw new RangeError("n must be a positive integer");
    var base = Math.floor(total / n);
    var remainder = total % n;
    var shares = [];
    for (var i = 0; i < n; i += 1) {
      shares.push(base + (i < remainder ? 1 : 0));
    }
    return shares;
  }

  return {
    halfUpPercent: halfUpPercent,
    formatYuan: formatYuan,
    normalizeModifiers: normalizeModifiers,
    unitPrice: unitPrice,
    modifierKey: modifierKey,
    couponById: couponById,
    couponStatus: couponStatus,
    couponDiscount: couponDiscount,
    fullReductionFor: fullReductionFor,
    priceCart: priceCart,
    splitBill: splitBill,
    normalizeNote: normalizeNote,
  };
});
