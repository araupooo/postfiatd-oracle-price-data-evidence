# Index — 2026-12-23 oracle price-data set, update, and delete

Pinned postfiatd `0085a1ff885d6a446369cf73a4430f75af22be55`.
Every claim in REPORT.md maps to a pinned citation or a harness case.
Literal-table cases are self-consistency guards labelled
documented-only; citations are source truth for those values
(`harness/model.py`, output in `logs/harness.json` / `logs/harness.log`).
SetOracle.cpp / SetOracle.h / DeleteOracle.cpp / DeleteOracle.h /
Transactor.cpp / Transactor.h = `src/xrpld/app/tx/detail/<name>`;
GetAggregatePrice.cpp = `src/xrpld/rpc/handlers/GetAggregatePrice.cpp`;
Protocol.h / TER.h / TxFlags.h / Fees.h / STAmount.h / Issue.h =
`include/xrpl/protocol/<name>`; chrono.h = `include/xrpl/basics/chrono.h`;
transactions.macro / features.macro / ledger_entries.macro /
sfields.macro = `include/xrpl/protocol/detail/<name>`;
InnerObjectFormats.cpp / Indexes.cpp / STAmount.cpp / Issue.cpp =
`src/libxrpl/protocol/<name>`; DeleteAccount.cpp =
`src/xrpld/app/tx/detail/DeleteAccount.cpp`.

| Claim | Source / case | Label |
|---|---|---|
| Types 51/52, delegatable, field tables (S1) | transactions.macro:660-688 (transcribed literals) | documented-only |
| Ledger entry ltORACLE 0x0080, field optionality (S1) | ledger_entries.macro:436-451; bounds_and_type_constants | documented-only |
| Inner PriceData fields, price optional, scale default (S1) | InnerObjectFormats.cpp:142-150 | documented-only |
| Field types; negative price/scale unrepresentable (S1) | sfields.macro:39,81,118,161,293,317,318,362,363,408,441; SetOracle.cpp search | documented-only |
| Type-feature temDISABLED before flags/fields (S1) | transactions.macro:666,683; Transactor.h:412-435; amendment_gate_before_flags_and_preflight | verified |
| No checkExtraFeatures/getFlagsMask override; universal mask only (S1) | SetOracle.cpp/.h, DeleteOracle.cpp/.h (search); Transactor.h:375-379; Transactor.cpp:87-93,302-306; TxFlags.h:60-63 | verified |
| Delete preflight unconditional (S1/S8) | DeleteOracle.cpp:29-33; amendment_gate_before_flags_and_preflight | verified |
| Keylet identity (account, documentID), namespace R (S1) | Indexes.cpp:92,527-531; document_id_collision_is_per_account (tuple identity assumption) | modelled |
| No document-ID range check (S1) | SetOracle.cpp, DeleteOracle.cpp (search) | documented-only |
| Preflight empty/too-large/length bounds and order (S2) | SetOracle.cpp:39-59; Protocol.h:292,295,298,301; set_preflight_bounds_and_order | verified |
| Time window ±300s inclusive, stale/future, epoch floor (S3) | SetOracle.cpp:69-84; Protocol.h:306; chrono.h:55-59; last_update_time_window | verified |
| closeTime < 300 tecINTERNAL (S3) | SetOracle.cpp:80-81; last_update_time_window | modelled |
| No expiry field; freshness only in RPC threshold (S3) | ledger_entries.macro:439-451; GetAggregatePrice.cpp:313-338 | documented-only |
| Pair loop: base=quote, duplicate, scale>20, delete marker (S4) | SetOracle.cpp:86-109; Protocol.h:310; pair_loop_rules | verified |
| Pair-loop per-entry branch order (S4) | SetOracle.cpp:94-109; pair_loop_branch_order (reason returned by firing check) | modelled |
| Zero price present, not delete marker, not rejected (S4/S9) | SetOracle.cpp:103-108; zero_price_is_present_not_delete_marker | verified |
| Reversed pair distinct key (S4) | SetOracle.cpp:31-37,98; pair_loop_rules | modelled |
| Create requires provider + asset class (S5) | SetOracle.cpp:151-159; create_preclaim_and_reserve | verified |
| Update newer-time, provider/asset-class consistency (S5) | SetOracle.cpp:120-130; update_preclaim_rules | verified |
| Merge retain/delete, pair-not-found, empty, too-large (S5) | SetOracle.cpp:132-164; update_merge_delete_and_empty | verified |
| Reserve tiers >5 = 2 else 1; reserve formula (S5) | SetOracle.cpp:146-149,158,166-171; Fees.h:49-53; owner_delta_tiers | verified |
| Reserve exact boundary, zero-adjust still checked (S5) | SetOracle.cpp:166-171; reserve_exact_boundary, update_reserve_adjust_wraparound | modelled |
| Tier-shrink uint32 adjust wraparound (S5) | SetOracle.cpp:119,149,166-167; update_reserve_adjust_wraparound | modelled |
| Set preclaim exact branch order (S5) | SetOracle.cpp:61-174; set_preclaim_branch_order | modelled |
| Create apply fields, docID only under fix (S6) | SetOracle.cpp:282-313; apply_create_order_and_keylet_fix | verified |
| Create series order with/without fixPriceOracleOrder (S6) | SetOracle.cpp:292-309; apply_create_order_and_keylet_fix | verified |
| Create dirInsert tecDIR_FULL, owner-count tier (S6) | SetOracle.cpp:315-326; apply_create_order_and_keylet_fix | modelled |
| Update sorted series, retained price/scale stripped (S7) | SetOracle.cpp:217-261; apply_update_strips_retained_price | verified |
| Update delete/add pair, URI replace/keep, docID backfill (S7) | SetOracle.cpp:234-269; apply_update_delete_add_uri_docid_delta | verified |
| Update owner-count tier delta (S7) | SetOracle.cpp:271-276; apply_update_delete_add_uri_docid_delta | verified |
| Delete preclaim order, tecNO_ENTRY, unreachable owner check (S8) | DeleteOracle.cpp:35-57; delete_preclaim_rules | verified |
| Delete apply, dirRemove tefBAD_LEDGER, tier release (S8) | DeleteOracle.cpp:59-100; delete_apply_and_reserve_release | verified |
| Non-owner delete/create collision semantics (S8) | Indexes.cpp:528-531; document_id_collision_is_per_account (tuple identity assumption) | modelled |
| Delete helper reused in account deletion (S8) | DeleteAccount.cpp:161-171,217-218 | documented-only |
| Scale conversion price * 10^-scale exact (S9) | GetAggregatePrice.cpp:294-300; price_scale_conversion_exact | verified |
| Zero price included in aggregation (S9) | GetAggregatePrice.cpp:290 (presence test); zero_price_is_present_not_delete_marker (composed aggregate) | modelled |
| Canonicalise mantissa bounds, truncation (S9) | STAmount.cpp:971-1007; STAmount.h:65-72,132-142; Issue.h:123-130; Issue.cpp:66-75; canonicalisation_truncation_modelled | modelled |
| Divide +5 sub-unit rounding (S9) | STAmount.cpp:1319-1361 | documented-only |
| RPC oracles/trim parameter bounds (S10) | GetAggregatePrice.cpp:158-166,217-229; Protocol.h:314; aggregate_params_bounds | verified |
| RPC history walk bound maxHistory 3 (S10) | GetAggregatePrice.cpp:41-117; aggregate_history_walk | modelled |
| RPC empty set rpcOBJECT_NOT_FOUND (S10) | GetAggregatePrice.cpp:307-311; aggregate_trim_and_threshold | verified |
| RPC time_threshold inclusive keep rule, lastUpdateTime >= latest - threshold, upperBound > oldest guard (S10) | GetAggregatePrice.cpp:36-39,313-326; aggregate_trim_and_threshold | verified |
| RPC mean/sample sd/median/trim arithmetic (S10) | GetAggregatePrice.cpp:119-142,341-378; aggregate_median_mean_sd, aggregate_scaled_prices, aggregate_trim_and_threshold | verified (exact model); canonicalisation modelled; divide rounding documented-only |
| Exact result-code values (S11) | TER.h:87-144,166-188,214-228,244,281-364 (transcribed literals); exact_result_codes | documented-only |
| Constants digest integrity guard | harness/model.py constants_canonical_sha256_full | documented-only |
| Live amendments, reserves, ledger/RPC state (S12) | no live source in this pack | unproven |
