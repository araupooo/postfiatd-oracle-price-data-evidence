# Postfiatd oracle price-data set, update, and delete evidence

Pinned commit: `0085a1ff885d6a446369cf73a4430f75af22be55`
(postfiatorg/postfiatd). Every line citation below was verified with
`grep -n` / direct reads on a local checkout at that pin
(`git rev-parse HEAD` equal to the pin). Labels: **verified** =
citation plus harness case; **modelled** = branch order or state
transition reproduced in `harness/model.py`; **documented-only** =
cited in source, not modelled; **unproven** = not established by
this pack. Literal-table cases (`bounds_and_type_constants`,
`exact_result_codes`) compare transcribed literals against literals:
they are self-consistency guards only, labelled **documented-only**,
with the citations as source truth; they do not verify the values.
The constants digest case is an integrity guard over the transcribed
table, not source verification. Where a case element is an input
assumption (account existence, balances, reserve settings, close
time, directory-insert/remove success, amendment booleans), that is
stated at the claim.

Limits, stated plainly: no live node was run, no transaction was
signed or applied, no RPC was called, and no ledger was observed.
Live behaviour, amendment state (featurePriceOracle,
fixPriceOracleOrder, fixIncludeKeyletFields), configured
reserve/fee settings, the STNumber/STAmount canonicalise switchover
state, and actual account, oracle, balance, and directory state are
**unproven**. At the pin featurePriceOracle is declared
`Supported::yes, VoteBehavior::DefaultYes` and fixPriceOracleOrder
and fixIncludeKeyletFields are `Supported::yes,
VoteBehavior::DefaultNo` (features.macro:38,42,77); what any running
network has enabled is **unproven**. The harness is a synthetic
Python-stdlib model over the cited rules: accounts are synthetic
labels, amendment booleans and reserve settings are inputs, prices
are exact fractions `price * 10^-scale` before the separately
labelled canonicalisation simulation in section 9. It does not
reproduce signature cryptography, STObject serialization, keylet
hashing, currency-code canonicalisation, or the RPC JSON layer.
Search results stated as "none found" cover the files named, at the
pin, and nothing wider.

File shorthands: SetOracle.cpp / SetOracle.h / DeleteOracle.cpp /
DeleteOracle.h / Transactor.cpp / Transactor.h =
`src/xrpld/app/tx/detail/<name>`; GetAggregatePrice.cpp =
`src/xrpld/rpc/handlers/GetAggregatePrice.cpp`; Protocol.h / TER.h /
TxFlags.h / Fees.h / STAmount.h / Issue.h / Indexes.h =
`include/xrpl/protocol/<name>`; chrono.h =
`include/xrpl/basics/chrono.h`; transactions.macro / features.macro /
ledger_entries.macro / sfields.macro =
`include/xrpl/protocol/detail/<name>`; InnerObjectFormats.cpp /
Indexes.cpp / STAmount.cpp / Issue.cpp =
`src/libxrpl/protocol/<name>`.

## 1. Transaction types, fields, amendment gate, flags

**documented-only** (transcribed literals; citations are source
truth): OracleSet is `ttORACLE_SET` 51, delegatable, gated by
featurePriceOracle, fields sfOracleDocumentID (required), sfProvider,
sfURI, sfAssetClass (optional), sfLastUpdateTime and
sfPriceDataSeries (required) (transactions.macro:660-675).
OracleDelete is `ttORACLE_DELETE` 52, delegatable, same feature,
only sfOracleDocumentID required (transactions.macro:677-688). The
ledger object is `ltORACLE` 0x0080 with sfOwner, sfProvider,
sfPriceDataSeries, sfAssetClass, sfLastUpdateTime, sfOwnerNode,
sfPreviousTxnID, sfPreviousTxnLgrSeq required and
sfOracleDocumentID, sfURI optional (ledger_entries.macro:436-451).
The inner PriceData object requires sfBaseAsset and sfQuoteAsset,
sfAssetPrice is optional, sfScale is soeDEFAULT
(InnerObjectFormats.cpp:142-150). Field types: sfScale UINT8,
sfLastUpdateTime UINT32, sfOracleDocumentID UINT32, sfAssetPrice
UINT64, sfURI/sfAssetClass/sfProvider VL, sfBaseAsset/sfQuoteAsset
CURRENCY, sfPriceData OBJECT, sfPriceDataSeries ARRAY
(sfields.macro:39,81,118,161,293,317,318,362,363,408,441). Because
sfAssetPrice is UINT64 and sfScale is UINT8, a negative price or
scale cannot be represented in a serialized transaction at all
(**verified** by type; no negative-value branch exists in
SetOracle.cpp:31-332, search of that file).

**verified** (`amendment_gate_before_flags_and_preflight`): the
generic `invokePreflight` checks the transaction-type feature first
and returns temDISABLED before flag or field checks, then
checkExtraFeatures, then preflight1 with the flags mask, then the
specific preflight (Transactor.h:412-435). Neither SetOracle nor
DeleteOracle overrides checkExtraFeatures or getFlagsMask (search:
none found in SetOracle.cpp/.h, DeleteOracle.cpp/.h), so the base
checkExtraFeatures returns true (Transactor.h:375-379) and the base
mask is tfUniversalMask (Transactor.cpp:302-306), i.e. only
tfFullyCanonicalSig (0x80000000) and tfInnerBatchTxn (0x40000000)
are permitted flags (TxFlags.h:60-63); any other flag bit returns
temINVALID_FLAG in preflight0 (Transactor.cpp:87-93). An
amendment-blocked OracleSet/OracleDelete therefore fails
temDISABLED even if its fields are also malformed (**modelled**
branch order). OracleDelete's own preflight is unconditional
tesSUCCESS (DeleteOracle.cpp:29-33), so beyond the generic gate it
has no preflight field checks.

The oracle object identity is the keylet over (account,
documentID) with namespace 'R' (Indexes.cpp:92,527-531)
(**documented-only** hashing; identity semantics **modelled** in
`document_id_collision_is_per_account`, whose (account, documentID)
tuple restates the modelled identity assumption rather than verifying
keylet hashing, with the citations as source truth): the same
document ID under a different account is a different object, so a non-owner setting
that document ID creates their own oracle and a non-owner deleting
it finds no entry (sections 5 and 8). There is no document-ID range
check in SetOracle.cpp or DeleteOracle.cpp (search: none found);
any UINT32 value, including 0, passes these transactors
(**documented-only**).

## 2. OracleSet preflight bounds

**verified** (`set_preflight_bounds_and_order`): preflight checks,
in exact order (SetOracle.cpp:39-59): empty price-data series
returns temARRAY_EMPTY; more than maxOracleDataSeries (10,
Protocol.h:298) entries returns temARRAY_TOO_LARGE; then a present
sfProvider longer than maxOracleProvider (256, Protocol.h:295), a
present sfURI longer than maxOracleURI (256, Protocol.h:292), or a
present sfAssetClass longer than maxOracleSymbolClass (16,
Protocol.h:301) — or any of the three present but empty — returns
temMALFORMED. Absent provider/URI/asset-class pass preflight;
whether they are required is a preclaim create/update question
(section 5). The array checks precede the length checks, so an
11-entry series with an over-long provider returns
temARRAY_TOO_LARGE, not temMALFORMED (**modelled** order). Lengths
are the serialized VL byte lengths as read by the code
(SetOracle.cpp:48-56); character-encoding validity of provider,
URI, or asset class is not checked in this transactor
(**documented-only**, search of SetOracle.cpp).

## 3. Last-update-time and staleness

**verified** (`last_update_time_window`): preclaim first requires
the setter account to exist, else terNO_ACCOUNT
(SetOracle.cpp:64-67; account existence is an input assumption).
The tx sfLastUpdateTime is compared as Unix seconds: a value below
epoch_offset (946684800, chrono.h:55-59) returns
tecINVALID_UPDATE_TIME (SetOracle.cpp:75-79). Subtracting the
offset gives the post-2000-epoch value, which must lie within
maxLastUpdateTimeDelta (300 seconds, Protocol.h:306) of the last
closed ledger close time, bounds inclusive: exactly close-300 and
exactly close+300 pass, close-301 (stale) and close+301 (future)
return tecINVALID_UPDATE_TIME (SetOracle.cpp:80-84). A close time
below 300 returns tecINTERNAL before the window check
(SetOracle.cpp:80-81; unreachable on any real ledger,
**documented-only** reachability). There is no separate staleness
allowance beyond this ±300 second window at set time, and no
expiry field on the oracle object (ledger_entries.macro:439-451):
a stored price simply ages; freshness filtering exists only in the
aggregate RPC time_threshold (section 10) (**documented-only**).
On update, the tx time must additionally be strictly greater than
the stored sfLastUpdateTime, else tecINVALID_UPDATE_TIME
(SetOracle.cpp:125-127; section 5).

## 4. Price-data pair loop

**verified** (`pair_loop_rules`; per-entry branch order
**modelled** in `pair_loop_branch_order`, whose reason is returned
by the check that actually fires): after
the time check, preclaim reads the existing oracle at
keylet(account, documentID) and walks the tx series in order
(SetOracle.cpp:86-109). Per entry, in exact order: base asset equal
to quote asset returns temMALFORMED; a (base, quote) pair already
seen in this tx — priced or delete-marker — returns temMALFORMED
(duplicate pair); a present sfScale greater than maxPriceScale
(20, Protocol.h:310) returns temMALFORMED (invalid scale; scale 20
passes, absent scale passes); then an entry with sfAssetPrice
present is a priced pair, an entry without it is a delete marker
only if an oracle already exists, and a delete marker on create
returns temMALFORMED. A zero sfAssetPrice is present, so it is a
priced pair, not a delete marker, and no branch rejects it
(SetOracle.cpp:103-108; `zero_price_is_present_not_delete_marker`).
The reversed pair (BTC, USD) is a distinct key from (USD, BTC) and
both may appear in one series (**modelled** from the ordered-pair
key at SetOracle.cpp:31-37,98). Pair identity uses only the
currency codes (tokenPairKey, SetOracle.cpp:31-37); there is no
issuer component to compare (**documented-only**).

## 5. Create vs update preclaim and reserve

**verified** (`create_preclaim_and_reserve`,
`reserve_exact_boundary`, `update_preclaim_rules`,
`update_merge_delete_and_empty`, `update_reserve_adjust_wraparound`,
`set_preclaim_branch_order`): existence of the object at
keylet(account, documentID) selects update vs create
(SetOracle.cpp:86-87,120,151); ownership is implicit in the keylet,
so there is no separate owner check and no way to update another
account's oracle — a colliding document ID under the caller's
account is simply a create (section 1).

Update (SetOracle.cpp:120-150), in order: tx lastUpdateTime not
strictly newer than stored returns tecINVALID_UPDATE_TIME; a
present sfProvider or sfAssetClass differing from the stored value
returns temMALFORMED (absent or identical passes; sfURI has no
consistency check and may change freely); stored pairs not priced
in the tx are retained, stored pairs named by a delete marker are
removed, and a delete marker naming a pair that is not stored
returns tecTOKEN_PAIR_NOT_FOUND. Create (SetOracle.cpp:151-159):
sfProvider and sfAssetClass must both be present, else
temMALFORMED (sfURI stays optional). After the merge, an empty
resulting series returns tecARRAY_EMPTY (reachable by deleting
every stored pair) and a merged series over 10 returns
tecARRAY_TOO_LARGE (reachable only on update: 10 retained plus a
new priced pair, since preflight already caps the tx at 10)
(SetOracle.cpp:161-164).

Reserve: an oracle costs 1 owner-count unit, or 2 when its series
has more than 5 entries (SetOracle.cpp:146-149,158,232,271,322;
DeleteOracle.cpp:82-83). Preclaim computes adjustReserve as
new tier minus old tier on update (tier of the merged series vs
tier of the stored series) or the create tier, then requires
balance >= accountReserve(ownerCount + adjustReserve), else
tecINSUFFICIENT_RESERVE (SetOracle.cpp:166-171), where
accountReserve(n) = reserve base + n * increment (Fees.h:49-53;
base/increment are ledger settings, **unproven** values, modelled
as inputs). Exact boundary: balance equal to the reserve passes,
one drop below fails (**modelled**). Two faithful quirks: the
reserve check runs even when adjustReserve is 0, so an update that
changes nothing tier-wise still fails if the balance has fallen
below the full reserve for the current owner count; and on a
tier shrink (6 to 5 entries) adjustReserve is the uint32 value
4294967295 (1 - 2 wrapped, SetOracle.cpp:119,149), so
ownerCount + adjustReserve wraps in uint32 arithmetic to
ownerCount - 1 and the reserve is correctly computed for the lower
count (**modelled** wraparound, `update_reserve_adjust_wraparound`).

Exact preclaim branch order (**modelled**,
`set_preclaim_branch_order`): terNO_ACCOUNT, time-window
tecINVALID_UPDATE_TIME / tecINTERNAL, pair-loop temMALFORMED,
update tecINVALID_UPDATE_TIME (not newer), update provider/asset
class temMALFORMED or create missing-field temMALFORMED,
tecTOKEN_PAIR_NOT_FOUND, tecARRAY_EMPTY, tecARRAY_TOO_LARGE,
tecINSUFFICIENT_RESERVE, tesSUCCESS.

## 6. Create apply

**verified** (`apply_create_order_and_keylet_fix`): doApply on
create builds the object with sfOwner = account, sfProvider,
optional sfURI, sfAssetClass, sfLastUpdateTime from the tx
(SetOracle.cpp:282-313). sfOracleDocumentID is stored on the object
only when fixIncludeKeyletFields is enabled (SetOracle.cpp:284-287;
the field is optional in the ledger format,
ledger_entries.macro:441). Series ordering depends on
fixPriceOracleOrder: without it the tx array is stored as-is; with
it entries are rebuilt through a map keyed by (base, quote) and
stored in sorted pair order, copying price and scale-if-present
(SetOracle.cpp:292-309). The object is inserted into the owner
directory; failure returns tecDIR_FULL (SetOracle.cpp:315-318;
directory success is an input assumption), sfOwnerNode is set, the
owner count is increased by the tier (1 or 2), and failure to find
the account there returns tefINTERNAL (SetOracle.cpp:320-326;
**documented-only** reachability). Success returns tesSUCCESS
(SetOracle.cpp:329). doApply performs no re-validation of time,
pairs, or reserve (**documented-only** from SetOracle.cpp:198-330).

## 7. Update apply

**verified** (`apply_update_strips_retained_price`,
`apply_update_delete_add_uri_docid_delta`): doApply on update
rebuilds the series through a map keyed by (base, quote), so the
stored series is always in sorted pair order after an update
regardless of fixPriceOracleOrder (SetOracle.cpp:220-261). The
faithful quirk, stated in the source comment
(SetOracle.cpp:217-218): retained pairs are first rebuilt with
base and quote only — their stored price and scale are stripped —
and only pairs resent in the tx with sfAssetPrice get a price (and
scale, if the tx entry carries one; resending a price without a
scale leaves the scale absent). A tx entry without sfAssetPrice
deletes the pair; a priced entry for a new pair adds it
(SetOracle.cpp:234-257). So an update that prices one pair silently
un-prices every other retained pair in the stored object, while
the pair itself remains and still counts toward the series size
and reserve tier (**modelled** state transition). sfURI is replaced
only if present in the tx, sfLastUpdateTime is always overwritten,
and sfOracleDocumentID is backfilled only if absent and
fixIncludeKeyletFields is enabled (SetOracle.cpp:262-269). The
owner count is adjusted by the tier delta (-1, 0, or +1) when
nonzero, tefINTERNAL if the account cannot be found
(SetOracle.cpp:271-276), then tesSUCCESS (SetOracle.cpp:329).

## 8. DeleteOracle

**verified** (`delete_preclaim_rules`, `delete_apply_and_reserve_release`;
non-owner collision semantics **modelled** in
`document_id_collision_is_per_account`, tuple identity assumption as
in section 1): preflight is unconditional
tesSUCCESS beyond the generic feature/flag gate (section 1).
Preclaim, in order (DeleteOracle.cpp:35-57): account missing
returns terNO_ACCOUNT; no oracle at keylet(account, documentID)
returns tecNO_ENTRY — this is also the non-owner and wrong-document
-ID outcome, since the keylet is account-scoped; an owner mismatch
against sfOwner returns tecINTERNAL, which the source itself notes
cannot happen given the keylet lookup (DeleteOracle.cpp:48-55,
**documented-only** reachability). Apply (DeleteOracle.cpp:59-100):
a missing object at apply returns tecINTERNAL; owner-directory
removal failure returns tefBAD_LEDGER; a missing owner account
returns tecINTERNAL; otherwise the owner count is decreased by the
tier (1, or 2 when the stored series has more than 5 entries —
the same tier rule as create, so reserve release matches the
reserve taken), the object is erased, and tesSUCCESS is returned.
The same deleteOracle helper is reused for oracle cleanup during
account deletion (DeleteAccount.cpp:161-171,217-218;
**documented-only**, account-deletion rules are out of scope here).
Deleting a nonexistent oracle is therefore tecNO_ENTRY at preclaim,
never a silent success (**verified** for a missing keylet; the
non-owner equivalence is **modelled** as above).

## 9. Price arithmetic: scale, zero, rounding

**verified** (`price_scale_conversion_exact`): the only price
arithmetic in the pinned source is in the aggregate RPC, where a
stored entry becomes STAmount{noIssue(), assetPrice, -scale} with
scale 0 when sfScale is absent (GetAggregatePrice.cpp:294-300), so
the represented value is exactly assetPrice * 10^-scale: 740 at
scale 2 is 37/5, 740 with no scale is 740, 1 at scale 20 is
10^-20. Scale is bounded to 0..20 at set time (section 4); a
negative price or scale is unrepresentable (section 1). Zero price
is storable (section 4) and is included in aggregation because the
RPC tests sfAssetPrice presence, not nonzero value
(GetAggregatePrice.cpp:290) (**modelled** composed inclusion:
`zero_price_is_present_not_delete_marker` feeds the zero price into
the aggregate model, where it counts in size, mean, median, and
standard deviation; collection itself rests on the cited presence
test, not on the composition alone).

**modelled** (`canonicalisation_truncation_modelled`): STAmount
construction canonicalises (STAmount.h:132-142). noIssue() is not
the XRP issue, so it is non-integral (Issue.h:123-130,
Issue.cpp:66-75) and the IOU canonicalise path applies
(STAmount.cpp:971-1007): zero becomes mantissa 0, offset -100; a
nonzero mantissa is scaled up by exact powers of ten to at least
10^15, or divided down by truncating integer division to at most
10^16 - 1 (bounds STAmount.h:65-72). Small prices at large scale
are therefore exact (1 at scale 20 becomes mantissa 10^15, offset
-35), while a price with more than 16 significant digits loses its
low digits by truncation, not rounding (1234567890123456789 at
scale 9 canonicalises to mantissa 1234567890123456, offset -6, a
different value). This simulation follows the non-switchover path;
whether the STNumber switchover branch (STAmount.cpp:971-975) is
active on any network, and its exact rounding, is **unproven**.
Mean and even-median division go through STAmount divide, which
adds 5 after a scaled integer division before canonicalising
(STAmount.cpp:1319-1361); the harness shows exact fractions for
mean/median and does not reproduce that final sub-unit rounding
(**documented-only** rounding, exact values **verified** in
section 10).

## 10. Aggregate price RPC (not a transaction)

**verified** exact-fraction model (`aggregate_median_mean_sd`,
`aggregate_scaled_prices`, `aggregate_trim_and_threshold`,
`aggregate_params_bounds`; `aggregate_history_walk` **modelled** as
noted below; STAmount canonicalisation **modelled** and divide
rounding **documented-only**, section 9): doGetAggregatePrice
(GetAggregatePrice.cpp:152-381) takes an oracles array of
{account, oracle_document_id}, base_asset, quote_asset, optional
trim and time_threshold. Parameter bounds in source order: oracles
missing is a missing-field error; a non-array, empty, or
more-than-200 oracles array is rpcORACLE_MALFORMED
(GetAggregatePrice.cpp:158-166); trim, when present, must be
1..maxTrim (25, Protocol.h:314), so a present trim of 0 or 26 is
rpcINVALID_PARAMS while an absent trim means no trimming
(GetAggregatePrice.cpp:217-229). For each oracle it walks the
current object and up to three previous metadata versions
(maxHistory 3, GetAggregatePrice.cpp:41-117), stopping at the
first version containing the requested pair with a price; the
harness models only this visit bound and stop rule, not metadata
traversal (**modelled**). Collected prices are keyed by
lastUpdateTime descending and amount ascending in a bimap
(GetAggregatePrice.cpp:36-39). No collected price returns
rpcOBJECT_NOT_FOUND (GetAggregatePrice.cpp:307-311). A nonzero
time_threshold keeps prices with lastUpdateTime greater than or
equal to latest - threshold, equality included
(GetAggregatePrice.cpp:36-39,313-326): the left view is sorted
descending (std::greater), so erase(upper_bound(upperBound), end())
under that comparator drops only times strictly below upperBound
(latest - threshold, or oldestTime when latest <= threshold), and
the erase runs only when upperBound > oldestTime; the harness case
(times 100, 95, 90, 80, threshold 10) therefore keeps 100, 95, and
90 (size 3, mean 2, median 2, sample standard deviation 1.0) and
erases only 80. The inline comment at 318-320 states the direction
backwards relative to the code (**documented-only** observation).
Statistics: entire-set mean, sample standard deviation (divisor n-1, zero when
n = 1), and size (GetAggregatePrice.cpp:119-142,341-346); median is
the middle price for odd n and the mean of the two middle prices
for even n (GetAggregatePrice.cpp:353-365); a nonzero trim drops
floor(n * trim / 100) prices from each end before recomputing mean
and standard deviation (GetAggregatePrice.cpp:367-378). The
harness reproduces these with exact fractions and float square
roots for standard deviation; STAmount divide rounding inside mean
and even median is **documented-only** (section 9). RPC error-code
numeric values and JSON encoding are **documented-only** (not
transcribed).

## 11. Exact result codes

Values from TER.h:87-144 (tem), 166-188 (tef), 214-228 (ter), 244
(tes), 281-364 (tec), counting implicit enumerators from the
anchored values temMALFORMED -299, tefFAILURE -199, terRETRY -99,
tesSUCCESS 0, and the explicit tec values. **documented-only**
(citations are source truth; `exact_result_codes` is a literal
self-consistency guard, not verification of the values):
temMALFORMED -299, temINVALID_FLAG -276, temDISABLED -273,
temARRAY_EMPTY -253, temARRAY_TOO_LARGE -252, tefBAD_LEDGER -195,
tefINTERNAL -192, terNO_ACCOUNT -96, tesSUCCESS 0, tecDIR_FULL 121,
tecNO_ENTRY 140, tecINSUFFICIENT_RESERVE 141, tecINTERNAL 144,
tecINVALID_UPDATE_TIME 188, tecTOKEN_PAIR_NOT_FOUND 189,
tecARRAY_EMPTY 190, tecARRAY_TOO_LARGE 191.

## 12. What remains unproven

Live amendment activation for featurePriceOracle,
fixPriceOracleOrder, and fixIncludeKeyletFields, configured reserve
base/increment and fee settings, actual account/oracle/balance/
directory state, signature cryptography, STObject serialization,
keylet hashing, currency-code canonicalisation, the STNumber
switchover state and its exact rounding, RPC JSON encoding and
error-code numerics, metadata traversal in the aggregate history
walk, invariant checks after apply, delegation behaviour for these
delegatable types, and any behaviour of operations not searched
above are **unproven** by this pack. The harness establishes the
preflight bounds, time window, pair-loop rules, create/update/
delete branch orders, merge and reserve-tier arithmetic (including
the uint32 wraparound), the retained-pair price-stripping update
semantics, and exact scale/median/mean/trim arithmetic above at
the pinned commit; type, bound, and code values rest on their
citations, with literal-table cases and the constants digest as
self-consistency/integrity guards only. It establishes nothing
about a running ledger.
