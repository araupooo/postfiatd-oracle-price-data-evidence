#!/usr/bin/env python3
"""Offline postfiatd oracle price-data set/update/delete rules model.

Pinned postfiatd 0085a1ff885d6a446369cf73a4430f75af22be55.
Set: src/xrpld/app/tx/detail/SetOracle.cpp:31-332 (preflight 39-59,
preclaim 61-174, doApply 198-330); SetOracle.h:36-55.
Delete: src/xrpld/app/tx/detail/DeleteOracle.cpp:29-100;
DeleteOracle.h:36-62. Aggregate RPC (not a transaction):
src/xrpld/rpc/handlers/GetAggregatePrice.cpp:36-381.
Types/fields: include/xrpl/protocol/detail/transactions.macro:660-688;
ledger entry detail/ledger_entries.macro:436-451; inner PriceData
src/libxrpl/protocol/InnerObjectFormats.cpp:142-150; sfields
detail/sfields.macro:39,81,118,161,293,317,318,362,363,408,441.
Bounds: include/xrpl/protocol/Protocol.h:291-314. Epoch offset
include/xrpl/basics/chrono.h:47-59. Keylet:
src/libxrpl/protocol/Indexes.cpp:92,527-531. Generic gate/flags:
src/xrpld/app/tx/detail/Transactor.h:375-435, Transactor.cpp:45-96,
302-306; include/xrpl/protocol/TxFlags.h:60-63. Reserve:
include/xrpl/protocol/Fees.h:35-53. STAmount canonicalize/divide:
src/libxrpl/protocol/STAmount.cpp:897-1020,1319-1361;
include/xrpl/protocol/STAmount.h:65-72,132-142; noIssue non-integral:
include/xrpl/protocol/Issue.h:123-130, src/libxrpl/protocol/Issue.cpp:66-75.
Codes: include/xrpl/protocol/TER.h:87-144,166-188,214-228,244,281-364.
Features: include/xrpl/protocol/detail/features.macro:38,42,77.
Synthetic stdlib model only; it does not execute postfiatd code,
sign or apply a transaction, call RPC, or observe any ledger.
Accounts, balances, reserves, close times, directory success and
amendment booleans are synthetic inputs, not live-state claims.
Prices are exact fractions price * 10^-scale before the separately
labelled STAmount canonicalisation simulation.
"""
import hashlib, json, math, sys
from fractions import Fraction

PIN = "0085a1ff885d6a446369cf73a4430f75af22be55"
EPOCH_OFFSET = 946684800          # chrono.h:55-59
MAX_URI = 256                     # Protocol.h:292
MAX_PROVIDER = 256                # Protocol.h:295
MAX_SERIES = 10                   # Protocol.h:298
MAX_ASSET_CLASS = 16              # Protocol.h:301
MAX_TIME_DELTA = 300              # Protocol.h:306
MAX_SCALE = 20                    # Protocol.h:310
MAX_TRIM = 25                     # Protocol.h:314
MAX_ORACLES_RPC = 200             # GetAggregatePrice.cpp:158
MAX_HISTORY = 3                   # GetAggregatePrice.cpp:51
TT = {"ttORACLE_SET": 51, "ttORACLE_DELETE": 52}   # transactions.macro:664,681
LT_ORACLE = 0x0080                # ledger_entries.macro:439
TF_UNIVERSAL = 0x80000000 | 0x40000000             # TxFlags.h:60-62
TF_UNIVERSAL_MASK = (~TF_UNIVERSAL) & 0xFFFFFFFF   # TxFlags.h:63
# TER.h implicit enumerators counted from anchored values (see REPORT)
CODES = {"temMALFORMED": -299, "temINVALID_FLAG": -276,
         "temDISABLED": -273, "temARRAY_EMPTY": -253,
         "temARRAY_TOO_LARGE": -252, "tefBAD_LEDGER": -195,
         "tefINTERNAL": -192, "terNO_ACCOUNT": -96, "tesSUCCESS": 0,
         "tecDIR_FULL": 121, "tecNO_ENTRY": 140,
         "tecINSUFFICIENT_RESERVE": 141, "tecINTERNAL": 144,
         "tecINVALID_UPDATE_TIME": 188, "tecTOKEN_PAIR_NOT_FOUND": 189,
         "tecARRAY_EMPTY": 190, "tecARRAY_TOO_LARGE": 191}
CONSTANTS = {"pin": PIN, "epoch_offset": EPOCH_OFFSET,
             "max_oracle_uri": MAX_URI, "max_oracle_provider": MAX_PROVIDER,
             "max_oracle_data_series": MAX_SERIES,
             "max_oracle_symbol_class": MAX_ASSET_CLASS,
             "max_last_update_time_delta": MAX_TIME_DELTA,
             "max_price_scale": MAX_SCALE, "max_trim": MAX_TRIM,
             "max_oracles_rpc": MAX_ORACLES_RPC, "max_history": MAX_HISTORY,
             "tt": TT, "lt_oracle": LT_ORACLE,
             "tf_universal": TF_UNIVERSAL,
             "tf_universal_mask": TF_UNIVERSAL_MASK, "codes": CODES}
EXPECTED_CONSTANTS_SHA256 = "b80ed00c6cdbdcf4aa198a66bad2e4926eec01ddaa01dfe6e16951ef50d960b4"

CASES = []
def case(name, expected, got):
    CASES.append({"case": name, "expected": expected, "got": got,
                  "pass": expected == got})

# ---------- generic gate / flags (Transactor.h:412-435) ----------
def invoke_preflight(feature_enabled, flags, specific):
    # type feature first, then checkExtraFeatures (default true; no
    # override in SetOracle/DeleteOracle), then preflight1 flag mask
    # (base getFlagsMask = tfUniversalMask), then specific preflight
    if not feature_enabled:
        return "temDISABLED"
    if flags & TF_UNIVERSAL_MASK:
        return "temINVALID_FLAG"
    return specific

# ---------- OracleSet preflight (SetOracle.cpp:39-59) ----------
def set_preflight(series_len, provider_len, uri_len, asset_class_len):
    # lengths: None = field absent
    if series_len == 0:
        return "temARRAY_EMPTY"
    if series_len > MAX_SERIES:
        return "temARRAY_TOO_LARGE"
    for length, bound in ((provider_len, MAX_PROVIDER), (uri_len, MAX_URI),
                          (asset_class_len, MAX_ASSET_CLASS)):
        if length is not None and (length == 0 or length > bound):
            return "temMALFORMED"
    return "tesSUCCESS"

def delete_preflight():
    return "tesSUCCESS"  # DeleteOracle.cpp:29-33, unconditional

# ---------- lastUpdateTime (SetOracle.cpp:69-84) ----------
def time_check(close_time, last_update_time):
    # close_time: seconds in the post-2000 (ripple) epoch frame the
    # code compares in; last_update_time: tx value (Unix seconds)
    if last_update_time < EPOCH_OFFSET:
        return "tecINVALID_UPDATE_TIME"
    epoch = last_update_time - EPOCH_OFFSET
    if close_time < MAX_TIME_DELTA:
        return "tecINTERNAL"
    if epoch < close_time - MAX_TIME_DELTA or \
            epoch > close_time + MAX_TIME_DELTA:
        return "tecINVALID_UPDATE_TIME"
    return "tesSUCCESS"

# ---------- price-data pair loop (SetOracle.cpp:86-109) ----------
def _pair_loop_core(entries, sle_exists):
    # entry = (base, quote, price_or_None, scale_or_None); price None
    # means sfAssetPrice absent (a delete marker), price 0 is present.
    # Returns (code, branch_reason_or_None, pairs, pairs_del); the
    # reason is set by the actual check that fires, in source order
    # (SetOracle.cpp:94-109), so branch-order cases discriminate.
    pairs, pairs_del = set(), set()
    for base, quote, price, scale in entries:
        if base == quote:
            return ("temMALFORMED", "base==quote", None, None)
        key = (base, quote)
        if key in pairs or key in pairs_del:
            return ("temMALFORMED", "duplicate-pair", None, None)
        if scale is not None and scale > MAX_SCALE:
            return ("temMALFORMED", "scale>20", None, None)
        if price is not None:
            pairs.add(key)
        elif sle_exists:
            pairs_del.add(key)
        else:
            return ("temMALFORMED", "delete-marker-on-create",
                    None, None)
    return ("tesSUCCESS", None, sorted(pairs), sorted(pairs_del))

def pair_loop(entries, sle_exists):
    code, _reason, pairs, pairs_del = _pair_loop_core(entries, sle_exists)
    return code if code != "tesSUCCESS" else (pairs, pairs_del)

def pair_loop_reason(entries, sle_exists):
    code, reason, _pairs, _pairs_del = _pair_loop_core(
        entries, sle_exists)
    return code if reason is None else "%s:%s" % (code, reason)

def owner_delta(series_size):
    return 2 if series_size > 5 else 1  # SetOracle.cpp:146-158,322

def account_reserve(owner_count, base, increment):
    return base + owner_count * increment  # Fees.h:49-53

# ---------- OracleSet preclaim (SetOracle.cpp:61-174) ----------
def set_preclaim(account_exists, close_time, last_update_time, entries,
                 existing, provider, asset_class, balance, owner_count,
                 reserve_base, reserve_increment):
    # existing: None (create) or dict(provider, asset_class,
    # last_update_time, pairs=[(base,quote),...]); provider/asset_class
    # None = absent in tx. Returns (code, adjust_reserve_u32, merged)
    if not account_exists:
        return ("terNO_ACCOUNT", None, None)
    code = time_check(close_time, last_update_time)
    if code != "tesSUCCESS":
        return (code, None, None)
    loop = pair_loop(entries, existing is not None)
    if isinstance(loop, str):
        return (loop, None, None)
    pairs, pairs_del = set(loop[0]), set(loop[1])
    if existing is not None:  # update
        if last_update_time <= existing["last_update_time"]:
            return ("tecINVALID_UPDATE_TIME", None, None)
        for tx_value, key in ((provider, "provider"),
                              (asset_class, "asset_class")):
            if tx_value is not None and tx_value != existing[key]:
                return ("temMALFORMED", None, None)
        for key in existing["pairs"]:
            if key not in pairs:
                if key in pairs_del:
                    pairs_del.discard(key)
                else:
                    pairs.add(key)  # retained
        if pairs_del:
            return ("tecTOKEN_PAIR_NOT_FOUND", None, None)
        adjust = (owner_delta(len(pairs)) -
                  owner_delta(len(existing["pairs"]))) & 0xFFFFFFFF
    else:  # create
        if provider is None or asset_class is None:
            return ("temMALFORMED", None, None)
        adjust = owner_delta(len(pairs))
    if not pairs:
        return ("tecARRAY_EMPTY", None, None)
    if len(pairs) > MAX_SERIES:
        return ("tecARRAY_TOO_LARGE", None, None)
    reserve = account_reserve((owner_count + adjust) & 0xFFFFFFFF,
                              reserve_base, reserve_increment)
    if balance < reserve:
        return ("tecINSUFFICIENT_RESERVE", adjust, sorted(pairs))
    return ("tesSUCCESS", adjust, sorted(pairs))

# ---------- OracleSet doApply (SetOracle.cpp:198-330) ----------
def apply_create(entries, provider, uri, asset_class, doc_id,
                 fix_order, fix_keylet, dir_ok):
    # entry = (base, quote, price, scale_or_None); preclaim assumed ok
    if fix_order:
        series = [entries[k] for k in sorted(
            range(len(entries)),
            key=lambda i: (entries[i][0], entries[i][1]))]
    else:
        series = list(entries)  # raw tx array as-is
    if not dir_ok:
        return ("tecDIR_FULL", None, None)
    state = {"owner": "acct", "provider": provider, "uri": uri,
             "asset_class": asset_class,
             "series": [[b, q, p, s] for b, q, p, s in series]}
    if fix_keylet:
        state["oracle_document_id"] = doc_id
    return ("tesSUCCESS", state, owner_delta(len(series)))

def apply_update(existing_series, tx_entries, tx_uri, existing_uri,
                 has_doc_id, fix_keylet, doc_id):
    # existing_series/tx_entries: (base, quote, price_or_None, scale)
    # Retained pairs are rebuilt with base/quote ONLY: price and scale
    # are stripped unless the tx resends them (SetOracle.cpp:220-231)
    pairs = {}
    for base, quote, _p, _s in existing_series:
        pairs[(base, quote)] = [base, quote, None, None]
    old_count = owner_delta(len(pairs))
    for base, quote, price, scale in tx_entries:
        key = (base, quote)
        if price is None:
            pairs.pop(key, None)
        elif key in pairs:
            pairs[key][2] = price
            if scale is not None:
                pairs[key][3] = scale
        else:
            pairs[key] = [base, quote, price, scale]
    series = [pairs[k] for k in sorted(pairs)]
    uri = tx_uri if tx_uri is not None else existing_uri
    doc = doc_id if (not has_doc_id and fix_keylet) else \
        (doc_id if has_doc_id else None)
    return (series, uri, doc, owner_delta(len(pairs)) - old_count)

# ---------- OracleDelete (DeleteOracle.cpp:35-100) ----------
def delete_preclaim(account_exists, sle_exists, owner_match):
    if not account_exists:
        return "terNO_ACCOUNT"
    if not sle_exists:
        return "tecNO_ENTRY"
    if not owner_match:
        return "tecINTERNAL"  # unreachable via account+docID keylet
    return "tesSUCCESS"

def delete_apply(sle_exists, dir_remove_ok, owner_exists, series_size):
    if not sle_exists:
        return ("tecINTERNAL", None)
    if not dir_remove_ok:
        return ("tefBAD_LEDGER", None)
    if not owner_exists:
        return ("tecINTERNAL", None)
    return ("tesSUCCESS", -owner_delta(series_size))

def oracle_key(account, doc_id):
    return (account, doc_id)  # Indexes.cpp:528-531 keylet identity

# ---------- price arithmetic ----------
def price_value(price, scale):
    # GetAggregatePrice.cpp:294-300: STAmount{noIssue, price, -scale}
    return Fraction(price, 10 ** (scale or 0))

def canonical(price, scale):
    # Modelled IOU canonicalize (STAmount.cpp:971-1007, non-switchover
    # path; noIssue is non-integral): mantissa normalised to
    # [10^15, 10^16-1] by exact *10 or truncating //10
    value, offset = price, -(scale or 0)
    if value == 0:
        return (0, -100, "0")
    while value < 10 ** 15 and offset > -96:
        value *= 10
        offset -= 1
    while value > 10 ** 16 - 1:
        value //= 10
        offset += 1
    exact = Fraction(price, 10 ** (scale or 0))
    shown = Fraction(value) * Fraction(10) ** offset
    return (value, offset, str(shown) if shown == exact
            else "%s!=%s" % (shown, exact))

def aggregate(points, trim=0, time_threshold=0):
    # points: [(last_update_time, Fraction)]; GetAggregatePrice.cpp:
    # 307-378. Returns dict of exact fractions / float sd
    if not points:
        return "rpcOBJECT_NOT_FOUND"
    latest = max(t for t, _ in points)
    kept = list(points)
    if time_threshold:
        # GetAggregatePrice.cpp:36-39,313-326: prices.left is sorted
        # descending (std::greater), and erase(upper_bound(upperBound),
        # end()) under that comparator drops only times strictly below
        # upperBound; a time exactly equal to latest - threshold is
        # kept. The erase runs only when upperBound > oldestTime.
        oldest = min(t for t, _ in points)
        upper = latest - time_threshold if latest > time_threshold \
            else oldest
        if upper > oldest:
            kept = [(t, p) for t, p in kept if t >= upper]
    prices = sorted(p for _, p in kept)
    n = len(prices)
    def stats(vals):
        mean = sum(vals, Fraction(0)) / len(vals)
        if len(vals) > 1:
            var = sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)
            sd = round(math.sqrt(float(var)), 10)
        else:
            sd = 0
        return (str(mean), sd, len(vals))
    middle = n // 2
    median = (prices[middle - 1] + prices[middle]) / 2 if n % 2 == 0 \
        else prices[middle]
    out = {"time": latest, "entire": stats(prices),
           "median": str(median)}
    if trim:
        trim_count = n * trim // 100
        out["trimmed"] = stats(prices[trim_count:n - trim_count])
    return out

def aggregate_params(n_oracles, trim_present, trim):
    # GetAggregatePrice.cpp:158-166,217-229 (subset, in source order)
    if n_oracles == 0 or n_oracles > MAX_ORACLES_RPC:
        return "rpcORACLE_MALFORMED"
    if trim_present and (trim == 0 or trim > MAX_TRIM):
        return "rpcINVALID_PARAMS"
    return "ok"

def history_walk(found_at):
    # iteratePriceData: current object plus up to maxHistory=3 previous
    # metadata objects, stop when callback finds the pair
    # (GetAggregatePrice.cpp:51,73-116); found_at = index or None
    visited = []
    for i in range(0, MAX_HISTORY + 1):
        visited.append(i)
        if found_at == i:
            return (visited, True)
    return (visited, False)

# ================= cases =================
CLOSE = 800_000_000            # synthetic ripple-epoch close time
NOW = EPOCH_OFFSET + CLOSE     # tx lastUpdateTime at close
def ent(base, quote, price=740, scale=2):
    return (base, quote, price, scale)
def existing(pairs, lut=NOW - 10, provider="prov", asset_class="currency"):
    return {"provider": provider, "asset_class": asset_class,
            "last_update_time": lut, "pairs": pairs}

case("bounds_and_type_constants",
     [256, 256, 10, 16, 300, 20, 25, 200, 3, 51, 52, 128, 946684800],
     [MAX_URI, MAX_PROVIDER, MAX_SERIES, MAX_ASSET_CLASS, MAX_TIME_DELTA,
      MAX_SCALE, MAX_TRIM, MAX_ORACLES_RPC, MAX_HISTORY,
      TT["ttORACLE_SET"], TT["ttORACLE_DELETE"], LT_ORACLE, EPOCH_OFFSET])

case("amendment_gate_before_flags_and_preflight",
     ["temDISABLED", "temDISABLED", "temINVALID_FLAG", "temARRAY_EMPTY",
      "tesSUCCESS", "tesSUCCESS"],
     [invoke_preflight(False, 0, "temARRAY_EMPTY"),
      invoke_preflight(False, 0x1, "tesSUCCESS"),
      invoke_preflight(True, 0x1, "tesSUCCESS"),
      invoke_preflight(True, 0, set_preflight(0, None, None, None)),
      invoke_preflight(True, TF_UNIVERSAL, "tesSUCCESS"),
      invoke_preflight(True, 0, delete_preflight())])

case("set_preflight_bounds_and_order",
     ["temARRAY_EMPTY", "temARRAY_TOO_LARGE", "temARRAY_TOO_LARGE",
      "tesSUCCESS", "tesSUCCESS", "temMALFORMED", "temMALFORMED",
      "temMALFORMED", "temMALFORMED", "temMALFORMED", "tesSUCCESS"],
     [set_preflight(0, 999, None, None),
      set_preflight(11, 999, None, None),
      set_preflight(11, None, None, None),
      set_preflight(10, 256, 256, 16),
      set_preflight(1, None, None, None),
      set_preflight(1, 0, None, None),
      set_preflight(1, 257, None, None),
      set_preflight(1, None, 0, None),
      set_preflight(1, None, 257, None),
      set_preflight(1, None, None, 17),
      set_preflight(1, None, None, 16)])

case("last_update_time_window",
     ["tesSUCCESS", "tesSUCCESS", "tesSUCCESS",
      "tecINVALID_UPDATE_TIME", "tecINVALID_UPDATE_TIME",
      "tecINVALID_UPDATE_TIME", "tecINTERNAL", "tecINVALID_UPDATE_TIME"],
     [time_check(CLOSE, NOW),
      time_check(CLOSE, NOW - 300),          # stale bound inclusive
      time_check(CLOSE, NOW + 300),          # future bound inclusive
      time_check(CLOSE, NOW - 301),          # stale
      time_check(CLOSE, NOW + 301),          # future
      time_check(CLOSE, EPOCH_OFFSET - 1),   # before 2000 epoch
      time_check(299, EPOCH_OFFSET + 299),   # closeTime < delta
      time_check(CLOSE, 0)])

case("pair_loop_rules",
     ["temMALFORMED", "temMALFORMED", "temMALFORMED", "temMALFORMED",
      "temMALFORMED", "tesSUCCESS-pairs", "tesSUCCESS-del",
      "tesSUCCESS-zero", "tesSUCCESS-reversed"],
     [pair_loop([ent("USD", "USD")], False),
      pair_loop([ent("USD", "BTC"), ent("USD", "BTC", 1, 0)], False),
      pair_loop([ent("USD", "BTC"), ("USD", "BTC", None, None)], True),
      pair_loop([ent("USD", "BTC", 740, 21)], False),
      pair_loop([("USD", "BTC", None, None)], False),
      "tesSUCCESS-pairs" if pair_loop(
          [ent("USD", "BTC", 740, 20), ent("XRP", "USD", 1, None)],
          False) == ([("USD", "BTC"), ("XRP", "USD")], []) else "bad",
      "tesSUCCESS-del" if pair_loop(
          [("USD", "BTC", None, None)], True) == ([], [("USD", "BTC")])
      else "bad",
      "tesSUCCESS-zero" if pair_loop(
          [ent("USD", "BTC", 0, 2)], False) == ([("USD", "BTC")], [])
      else "bad",
      "tesSUCCESS-reversed" if pair_loop(
          [ent("USD", "BTC"), ent("BTC", "USD")], False)
      == ([("BTC", "USD"), ("USD", "BTC")], []) else "bad"])

case("pair_loop_branch_order",
     ["temMALFORMED:base==quote", "temMALFORMED:duplicate-pair",
      "temMALFORMED:scale>20", "temMALFORMED:delete-marker-on-create"],
     # Each input carries a later-branch defect too, and the reason is
     # returned by the check that actually fires (pair_loop_reason),
     # so a wrong check order changes the observed reason: base==quote
     # (also scale 99) before scale; duplicate (also scale 99) before
     # scale; scale 21 on a delete marker before price-absence handling
     [pair_loop_reason([ent("USD", "USD", 1, 99)], False),
      pair_loop_reason(
          [ent("USD", "BTC"), ent("USD", "BTC", 1, 99)], False),
      pair_loop_reason([("USD", "BTC", None, 21)], True),
      pair_loop_reason([("USD", "BTC", None, None)], False)])

case("create_preclaim_and_reserve",
     [("tesSUCCESS", 1), ("tesSUCCESS", 2), ("temMALFORMED", None),
      ("temMALFORMED", None), ("tecINSUFFICIENT_RESERVE", 1),
      ("tecINSUFFICIENT_RESERVE", 2), ("terNO_ACCOUNT", None)],
     [(lambda r: (r[0], r[1]))(set_preclaim(
         True, CLOSE, NOW, [ent("USD", "BTC")], None, "prov", "currency",
         10_000, 0, 1000, 200)),
      (lambda r: (r[0], r[1]))(set_preclaim(
         True, CLOSE, NOW,
         [ent("A%d" % i, "USD") for i in range(6)], None, "prov",
         "currency", 10_000, 0, 1000, 200)),
      (lambda r: (r[0], r[1]))(set_preclaim(
         True, CLOSE, NOW, [ent("USD", "BTC")], None, None, "currency",
         10_000, 0, 1000, 200)),
      (lambda r: (r[0], r[1]))(set_preclaim(
         True, CLOSE, NOW, [ent("USD", "BTC")], None, "prov", None,
         10_000, 0, 1000, 200)),
      # reserve = 1000 + (0+1)*200 = 1200; balance 1199 fails, 1200 ok
      (lambda r: (r[0], r[1]))(set_preclaim(
         True, CLOSE, NOW, [ent("USD", "BTC")], None, "prov", "currency",
         1199, 0, 1000, 200)),
      (lambda r: (r[0], r[1]))(set_preclaim(
         True, CLOSE, NOW,
         [ent("A%d" % i, "USD") for i in range(6)], None, "prov",
         "currency", 1399, 0, 1000, 200)),
      (lambda r: (r[0], r[1]))(set_preclaim(
         False, CLOSE, NOW, [ent("USD", "BTC")], None, "prov", "currency",
         10_000, 0, 1000, 200))])

case("reserve_exact_boundary",
     ["tesSUCCESS", "tecINSUFFICIENT_RESERVE"],
     [set_preclaim(True, CLOSE, NOW, [ent("USD", "BTC")], None, "prov",
                   "currency", 1200, 0, 1000, 200)[0],
      set_preclaim(True, CLOSE, NOW, [ent("USD", "BTC")], None, "prov",
                   "currency", 1200, 1, 1000, 200)[0]])

case("update_preclaim_rules",
     ["tecINVALID_UPDATE_TIME", "tecINVALID_UPDATE_TIME", "temMALFORMED",
      "temMALFORMED", "tesSUCCESS", "tesSUCCESS"],
     [set_preclaim(True, CLOSE, NOW - 10, [ent("USD", "BTC")],
                   existing([("USD", "BTC")]), None, None,
                   10_000, 1, 1000, 200)[0],          # not more recent
      set_preclaim(True, CLOSE, NOW - 11, [ent("USD", "BTC")],
                   existing([("USD", "BTC")], lut=NOW - 5), None, None,
                   10_000, 1, 1000, 200)[0],          # older than stored
      set_preclaim(True, CLOSE, NOW, [ent("USD", "BTC")],
                   existing([("USD", "BTC")]), "other", None,
                   10_000, 1, 1000, 200)[0],          # provider mismatch
      set_preclaim(True, CLOSE, NOW, [ent("USD", "BTC")],
                   existing([("USD", "BTC")]), None, "commodity",
                   10_000, 1, 1000, 200)[0],          # asset class mismatch
      set_preclaim(True, CLOSE, NOW, [ent("USD", "BTC")],
                   existing([("USD", "BTC")]), "prov", "currency",
                   10_000, 1, 1000, 200)[0],          # consistent repeats
      set_preclaim(True, CLOSE, NOW, [ent("USD", "BTC")],
                   existing([("USD", "BTC")]), None, None,
                   10_000, 1, 1000, 200)[0]])         # absent = keep

case("update_merge_delete_and_empty",
     [("tesSUCCESS", [("USD", "BTC"), ("XRP", "USD")]),
      ("tecTOKEN_PAIR_NOT_FOUND", None),
      ("tecARRAY_EMPTY", None),
      ("tecARRAY_TOO_LARGE", None)],
     [(lambda r: (r[0], r[2]))(set_preclaim(
         True, CLOSE, NOW, [ent("XRP", "USD", 5, 1)],
         existing([("USD", "BTC")]), None, None, 10_000, 1, 1000, 200)),
      (lambda r: (r[0], r[2]))(set_preclaim(
         True, CLOSE, NOW, [("EUR", "USD", None, None)],
         existing([("USD", "BTC")]), None, None, 10_000, 1, 1000, 200)),
      (lambda r: (r[0], r[2]))(set_preclaim(
         True, CLOSE, NOW, [("USD", "BTC", None, None)],
         existing([("USD", "BTC")]), None, None, 10_000, 1, 1000, 200)),
      # 10 retained + 1 new priced pair = 11 merged
      (lambda r: (r[0], r[2]))(set_preclaim(
         True, CLOSE, NOW, [ent("NEW", "USD")],
         existing([("A%d" % i, "USD") for i in range(10)]),
         None, None, 10_000, 2, 1000, 200))])

case("update_reserve_adjust_wraparound",
     [(0, "tesSUCCESS"), (4294967295, "tesSUCCESS"),
      (1, "tecINSUFFICIENT_RESERVE")],
     # same tier: adjust 0, reserve still checked in full
     [(lambda r: (r[1], r[0]))(set_preclaim(
         True, CLOSE, NOW, [ent("USD", "BTC")],
         existing([("USD", "BTC")]), None, None, 1200, 1, 1000, 200)),
      # shrink 6->5 pairs: adjust = 1-2 = -1 as uint32; ownerCount+adjust
      # wraps to ownerCount-1, so reserve uses the lower count
      (lambda r: (r[1], r[0]))(set_preclaim(
         True, CLOSE, NOW, [("A5", "USD", None, None)],
         existing([("A%d" % i, "USD") for i in range(6)]),
         None, None, 1200, 2, 1000, 200)),
      # grow 5->6: adjust 1; reserve 1000+(1+1)*200=1400 > 1399
      (lambda r: (r[1], r[0]))(set_preclaim(
         True, CLOSE, NOW, [ent("A5", "USD")],
         existing([("A%d" % i, "USD") for i in range(5)]),
         None, None, 1399, 1, 1000, 200))])

case("set_preclaim_branch_order",
     ["terNO_ACCOUNT", "tecINVALID_UPDATE_TIME", "temMALFORMED",
      "tecINVALID_UPDATE_TIME", "tecTOKEN_PAIR_NOT_FOUND",
      "tecARRAY_EMPTY"],
     [set_preclaim(False, CLOSE, 0, [ent("USD", "USD")], None, None,
                   None, 0, 0, 1000, 200)[0],
      set_preclaim(True, CLOSE, NOW + 301, [ent("USD", "USD")], None,
                   None, None, 0, 0, 1000, 200)[0],
      set_preclaim(True, CLOSE, NOW, [ent("USD", "USD")],
                   existing([("USD", "BTC")], lut=NOW), "other", None,
                   0, 1, 1000, 200)[0],
      set_preclaim(True, CLOSE, NOW, [ent("USD", "BTC")],
                   existing([("USD", "BTC")], lut=NOW), "other", None,
                   0, 1, 1000, 200)[0],
      set_preclaim(True, CLOSE, NOW, [("EUR", "USD", None, None)],
                   existing([("USD", "BTC")]), None, None,
                   0, 1, 1000, 200)[0],
      set_preclaim(True, CLOSE, NOW, [("USD", "BTC", None, None)],
                   existing([("USD", "BTC")]), None, None,
                   0, 1, 1000, 200)[0]])

case("apply_create_order_and_keylet_fix",
     [[["XRP", "USD", 5, 1], ["USD", "BTC", 740, 2]],
      [["USD", "BTC", 740, 2], ["XRP", "USD", 5, 1]],
      True, False, "tecDIR_FULL", 2],
     [apply_create([ent("XRP", "USD", 5, 1), ent("USD", "BTC")],
                   "prov", None, "currency", 7, False, False, True)[1]["series"],
      apply_create([ent("XRP", "USD", 5, 1), ent("USD", "BTC")],
                   "prov", None, "currency", 7, True, False, True)[1]["series"],
      "oracle_document_id" in apply_create(
          [ent("USD", "BTC")], "prov", None, "currency", 7,
          True, True, True)[1],
      "oracle_document_id" in apply_create(
          [ent("USD", "BTC")], "prov", None, "currency", 7,
          True, False, True)[1],
      apply_create([ent("USD", "BTC")], "prov", None, "currency", 7,
                   True, True, False)[0],
      apply_create([ent("A%d" % i, "USD") for i in range(6)],
                   "prov", None, "currency", 7, True, True, True)[2]])

case("apply_update_strips_retained_price",
     [[["USD", "BTC", None, None], ["XRP", "USD", 9, 1]],
      [["USD", "BTC", 741, 2], ["XRP", "USD", None, None]],
      [["USD", "BTC", 741, None]]],
     [apply_update([ent("USD", "BTC"), ent("XRP", "USD", 5, 1)],
                   [ent("XRP", "USD", 9, 1)], None, None,
                   True, True, 7)[0],
      apply_update([ent("USD", "BTC"), ent("XRP", "USD", 5, 1)],
                   [ent("USD", "BTC", 741, 2)], None, None,
                   True, True, 7)[0],
      # resent without scale: price set, scale stays absent (stripped)
      apply_update([ent("USD", "BTC")], [ent("USD", "BTC", 741, None)],
                   None, None, True, True, 7)[0]])

case("apply_update_delete_add_uri_docid_delta",
     [[["EUR", "USD", 3, 0], ["USD", "BTC", None, None]],
      "new-uri", "old-uri", 7, None, -1, 1],
     [apply_update([ent("USD", "BTC"), ent("XRP", "USD", 5, 1)],
                   [("XRP", "USD", None, None), ent("EUR", "USD", 3, 0)],
                   None, None, True, True, 7)[0],
      apply_update([ent("USD", "BTC")], [ent("USD", "BTC")],
                   "new-uri", "old-uri", True, True, 7)[1],
      apply_update([ent("USD", "BTC")], [ent("USD", "BTC")],
                   None, "old-uri", True, True, 7)[1],
      apply_update([ent("USD", "BTC")], [ent("USD", "BTC")],
                   None, None, False, True, 7)[2],
      apply_update([ent("USD", "BTC")], [ent("USD", "BTC")],
                   None, None, False, False, 7)[2],
      apply_update([ent("A%d" % i, "USD") for i in range(6)],
                   [("A5", "USD", None, None)] +
                   [ent("A%d" % i, "USD") for i in range(5)],
                   None, None, True, True, 7)[3],
      apply_update([ent("A%d" % i, "USD") for i in range(5)],
                   [ent("A5", "USD")] +
                   [ent("A%d" % i, "USD") for i in range(5)],
                   None, None, True, True, 7)[3]])

case("delete_preclaim_rules",
     ["terNO_ACCOUNT", "tecNO_ENTRY", "tecINTERNAL", "tesSUCCESS"],
     [delete_preclaim(False, False, False),
      delete_preclaim(True, False, False),
      delete_preclaim(True, True, False),
      delete_preclaim(True, True, True)])

case("delete_apply_and_reserve_release",
     [("tecINTERNAL", None), ("tefBAD_LEDGER", None),
      ("tecINTERNAL", None), ("tesSUCCESS", -1), ("tesSUCCESS", -2),
      ("tesSUCCESS", -1), ("tesSUCCESS", -2)],
     [delete_apply(False, True, True, 1),
      delete_apply(True, False, True, 1),
      delete_apply(True, True, False, 1),
      delete_apply(True, True, True, 1),
      delete_apply(True, True, True, 6),
      delete_apply(True, True, True, 5),
      delete_apply(True, True, True, 10)])

case("document_id_collision_is_per_account",
     [True, False, "tecNO_ENTRY", "tesSUCCESS"],
     # Modelled only: oracle_key is the (account, docID) tuple itself,
     # so tuple (in)equality restates the modelled identity assumption
     # (Indexes.cpp:528-531 is source truth); it does not verify keylet
     # hashing. The composed outcomes are delete-missing -> tecNO_ENTRY
     # and set-with-no-existing-object -> create-path tesSUCCESS.
     [oracle_key("alice", 7) == oracle_key("alice", 7),
      oracle_key("alice", 7) == oracle_key("bob", 7),
      # bob deleting alice's docID 7: keylet(bob,7) missing
      delete_preclaim(True, oracle_key("bob", 7) == oracle_key("alice", 7),
                      False),
      # bob setting docID 7: no existing object under bob -> create
      set_preclaim(True, CLOSE, NOW, [ent("USD", "BTC")], None, "prov",
                   "currency", 10_000, 0, 1000, 200)[0]])

case("price_scale_conversion_exact",
     ["37/5", "740", "0", "1/100000000000000000000", "123456789/1000000"],
     [str(price_value(740, 2)), str(price_value(740, None)),
      str(price_value(0, 2)), str(price_value(1, 20)),
      str(price_value(123456789, 6))])

case("zero_price_is_present_not_delete_marker",
     [([("USD", "BTC")], []),
      {"time": 100, "entire": ("1", 1.4142135624, 2), "median": "1"}],
     # Composed modelled inclusion: the zero price passes the pair
     # loop as a priced pair, and feeding price_value(0, 2) into
     # aggregate() counts it in size/mean/median/sd (0 and 2 -> mean
     # and median 1, size 2). That the RPC collects it rests on the
     # sfAssetPrice-presence test cited at GetAggregatePrice.cpp:290,
     # not on this composition alone.
     [pair_loop([ent("USD", "BTC", 0, 2)], True),
      aggregate([(100, price_value(0, 2)), (99, price_value(2, 0))])])

case("canonicalisation_truncation_modelled",
     [(0, -100, "0"), (1000000000000000, -35, "1/100000000000000000000"),
      (7400000000000000, -15, "37/5"),
      (1234567890123456, -6, "19290123283179/15625!="
       "1234567890123456789/1000000000")],
     [canonical(0, 2), canonical(1, 20), canonical(740, 2),
      canonical(1234567890123456789, 9)])

case("aggregate_median_mean_sd",
     [{"time": 100, "entire": ("2", 1.0, 3), "median": "2"},
      {"time": 100, "entire": ("5/2", 1.2909944487, 4), "median": "5/2"},
      {"time": 100, "entire": ("7", 0, 1), "median": "7"}],
     [aggregate([(100, Fraction(1)), (99, Fraction(2)),
                 (98, Fraction(3))]),
      aggregate([(100, Fraction(1)), (99, Fraction(2)),
                 (98, Fraction(3)), (97, Fraction(4))]),
      aggregate([(100, Fraction(7))])])

case("aggregate_scaled_prices",
     [{"time": 100, "entire": ("21/5", 4.5254833996, 2),
       "median": "21/5"}],
     [aggregate([(100, price_value(740, 2)), (99, price_value(10, 1))])])

case("aggregate_trim_and_threshold",
     [{"time": 100, "entire": ("11/2", 3.0276503541, 10),
       "median": "11/2", "trimmed": ("11/2", 1.8708286934, 6)},
      {"time": 100, "entire": ("2", 1.0, 3), "median": "2"},
      "rpcOBJECT_NOT_FOUND"],
     [aggregate([(100 - i, Fraction(i + 1)) for i in range(10)], trim=20),
      # threshold 10: keep t >= 100 - 10 = 90 (100, 95, 90; prices
      # 1, 2, 3 -> size 3, mean 2, median 2, sample sd 1.0); 80 erased.
      # Equality at the bound is kept (descending upper_bound).
      aggregate([(100, Fraction(1)), (95, Fraction(2)),
                 (90, Fraction(3)), (80, Fraction(4))],
                time_threshold=10),
      aggregate([])])

case("aggregate_params_bounds",
     ["rpcORACLE_MALFORMED", "rpcORACLE_MALFORMED", "rpcINVALID_PARAMS",
      "rpcINVALID_PARAMS", "ok", "ok", "ok"],
     [aggregate_params(0, False, 0), aggregate_params(201, False, 0),
      aggregate_params(1, True, 0), aggregate_params(1, True, 26),
      aggregate_params(200, True, 25), aggregate_params(1, True, 1),
      aggregate_params(1, False, 0)])

case("aggregate_history_walk",
     [([0], True), ([0, 1, 2], True), ([0, 1, 2, 3], False)],
     [history_walk(0), history_walk(2), history_walk(None)])

case("owner_delta_tiers",
     [1, 1, 2, 2],
     [owner_delta(1), owner_delta(5), owner_delta(6), owner_delta(10)])

case("exact_result_codes",
     [-299, -276, -273, -253, -252, -195, -192, -96, 0, 121, 140, 141,
      144, 188, 189, 190, 191],
     [CODES[k] for k in
      ["temMALFORMED", "temINVALID_FLAG", "temDISABLED", "temARRAY_EMPTY",
       "temARRAY_TOO_LARGE", "tefBAD_LEDGER", "tefINTERNAL",
       "terNO_ACCOUNT", "tesSUCCESS", "tecDIR_FULL", "tecNO_ENTRY",
       "tecINSUFFICIENT_RESERVE", "tecINTERNAL", "tecINVALID_UPDATE_TIME",
       "tecTOKEN_PAIR_NOT_FOUND", "tecARRAY_EMPTY", "tecARRAY_TOO_LARGE"]])

digest = hashlib.sha256(json.dumps(
    CONSTANTS, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
case("constants_canonical_sha256_full", EXPECTED_CONSTANTS_SHA256, digest)

out = {"cases": CASES, "constants_canonical_sha256": digest,
       "overall_pass": all(c["pass"] for c in CASES), "pinned_commit": PIN}
print(json.dumps(out, indent=2, sort_keys=True))
print("HARNESS %s: all %d cases passed" % (
    "PASS" if out["overall_pass"] else "FAIL", len(CASES)),
    file=sys.stderr)
sys.exit(0 if out["overall_pass"] else 1)
